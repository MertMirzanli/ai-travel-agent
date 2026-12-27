"""Restaurants, cafes and sights from Wikivoyage's own listings: with coordinates, opening hours
and prices as separate fields, also from the district pages of a big city."""
import datetime
import json
import math
import os
import re
import threading
import time
import unicodedata
from collections.abc import Callable

import requests

from travel_guide import CACHE_DAYS, CACHE_DIR, WIKIVOYAGE_API, NoGuide

KINDS = {"eat", "drink", "see", "do", "buy", "listing"}
PAGES_PER_REQUEST = 50
MAX_WALK_KM = 1.5
WALK_KM_PER_MINUTE = 0.06  # 80 m a minute, and streets are about a third longer than the straight line
VENUES_PER_DAY = 6
SHORT_WALK_KM = 0.8
SAME_PLACE_KM = 0.3
OLD_ENTRY = "2021"  # entries last looked at before this year come after the others
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_reading = threading.Lock()  # two tools ask for the same guide at the same time


def plain(text: str) -> str:
    """For comparing names: no accents, no capitals, no punctuation."""
    letters = unicodedata.normalize("NFKD", text.replace("ı", "i").replace("ł", "l").replace("ø", "o"))
    return " ".join(re.sub(r"[^\w\s]", " ", "".join(c for c in letters if not unicodedata.combining(c))).casefold().split())


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(a))


def _templates(wikitext: str) -> list[tuple[str, list[str]]]:
    """Every listing template as (kind, its fields). They can hold other templates and links,
    so the brackets are counted."""
    found = []
    for start in re.finditer(r"\{\{\s*(\w+)\s*(?=\|)", wikitext):
        if start[1].lower() not in KINDS:
            continue
        depth, fields, begin, at = 0, [], start.end() + 1, start.end()
        while at < len(wikitext):
            two = wikitext[at:at + 2]
            if two in ("{{", "[["):
                depth, at = depth + 1, at + 2
            elif two == "}}" and not depth:
                found.append((start[1].lower(), [*fields, wikitext[begin:at]]))
                break
            elif two in ("}}", "]]"):
                depth, at = depth - 1, at + 2
            else:
                if wikitext[at] == "|" and not depth:
                    fields.append(wikitext[begin:at])
                    begin = at + 1
                at += 1
    return found


def _text(wikitext: str) -> str:
    text = re.sub(r"<!--.*?-->|<ref.*?(?:/>|</ref>)", "", wikitext, flags=re.DOTALL)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", text)
    text = re.sub(r"\{\{\s*\w+\s*\|([^{}|]*)[^{}]*\}\}", r"\1", text)
    return " ".join(re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}", "", text).split())


def read_listings(page: str, wikitext: str) -> list[dict]:
    listings = []
    for kind, fields in _templates(wikitext):
        values = dict((part.strip() for part in field.split("=", 1)) for field in fields if "=" in field)
        name = _text(values.get("name", ""))
        if not name:
            continue
        try:
            spot = {"lat": float(values["lat"]), "lon": float(values["long"])}
        except (KeyError, ValueError):
            spot = {}
        kind = values.get("type", "").lower() if kind == "listing" else kind
        listings.append({
            "kind": kind, "name": name, "page": page, **spot,
            "also": [_text(values[key]) for key in ("alt", "wikipedia") if values.get(key)],
            "hours": _text(values.get("hours", "")), "price": _text(values.get("price", "")),
            "about": _text(values.get("content", "")), "checked": values.get("lastedit", "")[:4],
        })
    return listings


def _ask(headers: dict, **params) -> dict:
    response = requests.get(WIKIVOYAGE_API, params={"action": "query", "format": "json", "formatversion": 2, **params},
                            headers=headers, timeout=10)
    response.raise_for_status()
    return response.json()["query"]


def load(destination: str, headers: dict) -> dict:
    """The guide of a city and its districts: its "listings" and its whole "text" for looking up a
    name (see plain). Comes from disk when it was read before."""
    city = destination.split(",")[0].strip()
    file = CACHE_DIR / f"{re.sub(r'\W+', '-', city.lower())}.venues.json"
    with _reading:
        if file.exists() and time.time() - file.stat().st_mtime < CACHE_DAYS * 86400:
            return json.loads(file.read_text(encoding="utf-8"))
        page = _ask(headers, titles=city, redirects=1, prop="pageprops", ppprop="disambiguation")["pages"][0]
        if page.get("missing") or "disambiguation" in page.get("pageprops", {}):
            raise NoGuide(destination)
        districts = _ask(headers, list="allpages", apprefix=f"{page['title']}/", aplimit=100)["allpages"]
        titles = [page["title"], *(district["title"] for district in districts)]
        texts = {}
        for start in range(0, len(titles), PAGES_PER_REQUEST):
            for found in _ask(headers, titles="|".join(titles[start:start + PAGES_PER_REQUEST]), redirects=1,
                              prop="revisions", rvprop="content", rvslots="main")["pages"]:
                if found.get("revisions"):
                    texts[found["title"]] = found["revisions"][0]["slots"]["main"]["content"]
        guide = {
            "listings": [listing for title, text in texts.items() for listing in read_listings(title, text)],
            "text": plain(" ".join(texts.values())),
        }
        CACHE_DIR.mkdir(exist_ok=True)
        part = file.with_suffix(f".{os.getpid()}.part")
        part.write_text(json.dumps(guide), encoding="utf-8")
        part.replace(file)
        return guide


_DAY = r"(?:mondays?|mon|mo|m|tuesdays?|tues?|tu|wednesdays?|wed|we|w|thursdays?|thurs?|thu|th|fridays?|fri|fr|f" \
       r"|saturdays?|sat|sa|sundays?|sun|su)"
_DAYS = rf"{_DAY}\b(?:\s*(?:-|–|to|,|and|&|/|\s)\s*{_DAY}\b)*"
_UNSURE = re.compile(r"\b(?:1st|2nd|3rd|first|second|third|fourth|last|every other|most|some|jan|feb|mar|apr|may|june?|july?"
                     r"|aug|sept?|oct|nov|dec|winter|summer|spring|autumn|season|month|\d+ (?:jan|feb|mar))\w*", re.I)


def _weekdays(text: str) -> set[int]:
    def number(name: str) -> int:
        name = name.lower()
        return {"m": 0, "w": 2, "f": 4}.get(name, next((i for i, day in enumerate(WEEKDAYS) if day.startswith(name[:2])), 0))

    days: set[int] = set()
    for first, last in re.findall(rf"\b({_DAY})\b(?:\s*(?:-|–|to)\s*({_DAY})\b)?", text, re.I):
        start, end = number(first), number(last or first)
        days |= {(start + i) % 7 for i in range((end - start) % 7 + 1)}
    return days


def is_closed(hours: str, weekday: int) -> bool:
    """Whether these opening hours clearly say that a place is closed on this weekday (0 = Monday).
    People write them freely, so anything that isn't clear counts as open."""
    hours = re.sub(r"(?:,|&|\band\b)?\s*(?:on )?(?:public |bank |national )?holidays?\b", "", hours, flags=re.I)
    parts = [part for part in re.split(r"[;.()]|,\s*(?=closed)", hours) if part.strip()]
    for part in parts:
        says = re.search(rf"\bclosed (?:on |every )?({_DAYS})|\b({_DAYS})\s*:?\s*(?:closed|off)\b", part, re.I)
        if says and not _UNSURE.search(part):
            if weekday in _weekdays(says[1] or says[2]) and not re.search(r"\b(?:evening|morning|afternoon|lunch|night)", part, re.I):
                return True
    if _UNSURE.search(hours.split(";")[0]):  # what follows a semicolon only adds to the days before it
        return False
    opens = re.sub(r"^\s*open(?:ed)?:?\s+", "", hours, flags=re.I)
    if not re.match(rf"{_DAYS}\s*:?\s*(?:\d|$|,|;)", opens, re.I) or re.search(r"\bdaily\b|every day", opens, re.I):
        return False
    return weekday not in _weekdays(re.sub(rf"\b(?:closed (?:on )?{_DAYS}|{_DAYS}\s*(?:closed|off))\b", "", opens, flags=re.I))


def find(listings: list[dict], name: str) -> dict | None:
    """The listing of a sight by its name."""
    wanted = plain(name)
    return next((listing for listing in listings if wanted in {plain(known) for known in (listing["name"], *listing["also"])}),
                None)


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def for_days(listings: list[dict], sights: list[dict], start: datetime.date | None,
             hours_of: Callable[[str, datetime.date], str | None] = lambda name, date: None) -> list[dict]:
    """Per day of the trip: what the sights' opening hours say, and places to eat near them that are open.
    `hours_of` knows the hours of a sight on a date ("" when closed), or None; then the guide is asked."""
    days, used = [], set()
    for number in sorted({sight["day"] for sight in sights}):
        date = start + datetime.timedelta(days=number - 1) if start else None
        weekday = date.weekday() if date else None
        here = [sight for sight in sights if sight["day"] == number]
        hours = []
        for sight in here:
            listing = find(listings, sight["name"])
            known = hours_of(sight["name"], date) if date else None
            if known is not None:
                hours.append({"name": sight["name"], "hours": known or "closed on this date", "closed": not known})
            elif listing and listing["hours"]:
                closed = weekday is not None and is_closed(listing["hours"], weekday)
                hours.append({"name": sight["name"], "hours": _short(listing["hours"], 120), "closed": closed})
        near = []
        for listing in listings:
            if listing["kind"] not in ("eat", "drink") or "lat" not in listing or listing["name"] in used:
                continue
            if weekday is not None and is_closed(listing["hours"], weekday):
                continue
            sight = min(here, key=lambda s: distance_km(s["lat"], s["lon"], listing["lat"], listing["lon"]))
            km = distance_km(sight["lat"], sight["lon"], listing["lat"], listing["lon"])
            if km <= MAX_WALK_KM:
                near.append((listing["checked"] < OLD_ENTRY, km > SHORT_WALK_KM,
                             listing["kind"] == "drink" or not listing["about"], km, listing, sight))
        near.sort(key=lambda entry: entry[:4])
        food = []
        for *_, km, listing, sight in near[:VENUES_PER_DAY]:
            used.add(listing["name"])
            food.append({
                "name": listing["name"], "near": sight["name"], "walk_minutes": max(1, round(km / WALK_KM_PER_MINUTE)),
                **{key: _short(listing[key], limit) for key, limit in (("hours", 80), ("price", 60), ("about", 160)) if listing[key]},
                "page": listing["page"],
            })
        days.append({"day": number, **({"weekday": WEEKDAYS[weekday].capitalize()} if date else {}),
                     "opening_hours": hours, "places_to_eat": food})
    return days
