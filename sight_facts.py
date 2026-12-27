"""What a plan needs to work on the day itself: opening hours, entrance fee and website of a sight,
the way from one sight to the next, and the weather forecast. All of it is looked up, none of it
comes from a model. Hours and routes are OpenStreetMap data (ODbL)."""
import datetime
import re
import threading
import time
from difflib import SequenceMatcher

import requests

from venues import distance_km, plain

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
OVERPASS_API = "https://overpass-api.de/api/interpreter"
ROUTE_API = "https://routing.openstreetmap.de/routed-{0}/route/v1/{0}/{1}"
FORECAST_API = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16
TIMEOUT_S = 8
MAX_KM_OFF = 2  # the same name further away is another place
MAX_M_TO_ROAD = 500
LONG_WALK_MIN = 40  # from here on the time by car is given instead

# ---- Opening hours, as people write them in OpenStreetMap: "Mo-Fr 09:00-18:00; Tu off; Dec 25 off"

_DAYS = ("mo", "tu", "we", "th", "fr", "sa", "su")
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_DAY = f"(?:{'|'.join(_DAYS)})"
_DAY_LIST = rf"{_DAY}(?:\s*-\s*{_DAY})?(?:\s*,\s*{_DAY}(?:\s*-\s*{_DAY})?)*"
_DATE = rf"(?:{'|'.join(_MONTHS)})(?:\s*\d{{1,2}}(?!\d|:\d))?"
_DATE_LIST = rf"{_DATE}(?:\s*-\s*(?:{_DATE}|\d{{1,2}}(?!\d|:\d)))?(?:\s*,\s*{_DATE}(?:\s*-\s*(?:{_DATE}|\d{{1,2}}(?!\d|:\d)))?)*"
_RULE = re.compile(rf"(?:(?P<year>20\d\d)\s*)?(?:(?P<dates>{_DATE_LIST})\s*:?\s*)?(?:(?P<days>{_DAY_LIST})\s*:?\s*)?(?P<times>.*)")
_TIMES = re.compile(r"\d{1,2}:\d\d\s*-\s*\d{1,2}:\d\d(?:\s*,\s*\d{1,2}:\d\d\s*-\s*\d{1,2}:\d\d)*")


def _in_dates(dates: str, date: datetime.date) -> bool:
    today = (date.month, date.day)
    for part in dates.split(","):
        first, _, last = (piece.strip() for piece in part.partition("-"))
        month, day = _MONTHS.index(first[:3]) + 1, re.search(r"\d+", first)
        start = (month, int(day[0]) if day else 1)
        if not last:
            end = (month, start[1] if day else 31)
        elif last[:3] in _MONTHS:
            end_day = re.search(r"\d+", last)
            end = (_MONTHS.index(last[:3]) + 1, int(end_day[0]) if end_day else 31)
        else:
            end = (month, int(last))
        if start <= today <= end if start <= end else today >= start or today <= end:
            return True
    return False


def _in_days(days: str, date: datetime.date) -> bool:
    for part in days.split(","):
        first, _, last = (piece.strip() for piece in part.partition("-"))
        start, end = _DAYS.index(first), _DAYS.index(last or first)
        if (date.weekday() - start) % 7 <= (end - start) % 7:
            return True
    return False


def hours_on(text: str, date: datetime.date) -> str | None:
    """The hours of that date ("10:00-18:00"), "" when it is closed, None when the text does not
    say so clearly. A later rule replaces an earlier one, as OpenStreetMap defines it."""
    if re.search(r"appointment|\|\|", text, re.I):
        return None
    text = re.sub(r'"[^"]*"', " ", text).lower().replace("–", "-")
    text = re.sub(r"\bph\b\s*,|,\s*\bph\b", "", text)
    open_on_date, understood = "", False
    for group in text.split(";"):
        dates = year = None
        # "Nov-Feb: Mo-Sa 09:00-18:00, Su 10:30-18:00": the second half is about the same months.
        for number, rule in enumerate(re.split(rf"(?<=\d\d)\s*,\s*(?={_DAY}\b)|(?<=off)\s*,\s*(?=[a-z])", group)):
            rule = " ".join(rule.split())
            if not rule or rule.startswith("ph"):  # public holidays are not known here
                continue
            parts = _RULE.fullmatch(rule)
            times = re.sub(r"^open\s*|\s*open$", "", parts["times"]).strip()
            if times and not (_TIMES.fullmatch(times) or times in ("off", "closed", "24/7")):
                return None
            dates, year = parts["dates"] or (dates if number else None), parts["year"] or (year if number else None)
            if (year and int(year) != date.year) or (dates and not _in_dates(dates, date)):
                understood = True
                continue
            if parts["days"] and not _in_days(parts["days"], date):
                understood = True
                continue
            if not times:
                return None
            understood = True
            now = "" if times in ("off", "closed") else "00:00-24:00" if times == "24/7" else re.sub(r"\s*-\s*", "-", times)
            open_on_date = f"{open_on_date}, {now}" if number and now and open_on_date else now
    return open_on_date if understood else None


# ---- Look-ups

def _wikidata_ids(names: list[str], headers: dict) -> dict[str, str]:
    response = requests.get(WIKIPEDIA_API, params={
        "action": "query", "format": "json", "formatversion": 2, "redirects": 1, "prop": "pageprops",
        "ppprop": "wikibase_item", "titles": "|".join(names)}, headers=headers, timeout=TIMEOUT_S)
    response.raise_for_status()
    query = response.json().get("query", {})
    renamed = {row["from"]: row["to"] for row in query.get("normalized", []) + query.get("redirects", [])}
    ids = {page["title"]: page["pageprops"]["wikibase_item"] for page in query.get("pages", []) if page.get("pageprops")}
    found = {}
    for name in names:
        title = renamed.get(name, name)
        title = renamed.get(title, title)
        if title in ids:
            found[name] = ids[title]
    return found


def _is_street(tags: dict) -> bool:
    """A street, square or bridge has no door, so nobody writes down hours for it."""
    outside = "highway" in tags or tags.get("place") == "square" or tags.get("man_made") == "bridge" or tags.get("type") == "street"
    return outside and not tags.keys() & {"amenity", "shop", "building", "fee", "leisure"}


def sight_facts(places: list[dict], headers: dict) -> dict[str, dict]:
    """By name: "hours" as written in OpenStreetMap, "website", "fee" (yes, no or an amount) and "checked",
    the month somebody last confirmed the entry. The sight is found through its Wikipedia article."""
    names = list(dict.fromkeys(place["name"] for place in places))[:50]
    ids = _wikidata_ids(names, headers) if names else {}
    if not ids:
        return {}
    wanted = "|".join(sorted({item for item in ids.values() if re.fullmatch(r"Q\d+", item)}))
    response = requests.post(OVERPASS_API, headers=headers, timeout=TIMEOUT_S, data={
        "data": f'[out:json][timeout:{TIMEOUT_S}];nwr["wikidata"~"^({wanted})$"];out tags center;'})
    response.raise_for_status()
    entries: dict[str, list[dict]] = {}
    for entry in response.json().get("elements", []):
        entries.setdefault(entry["tags"]["wikidata"], []).append(entry)

    facts = {}
    for place in places:
        def rank(entry: dict) -> tuple:
            tags = entry["tags"]
            known = [tags[key] for key in ("name", "name:en", "int_name") if tags.get(key)]
            return bool(tags.get("opening_hours")), max(
                (SequenceMatcher(None, plain(name), plain(place["name"])).ratio() for name in known), default=0)

        near = [entry for entry in entries.get(ids.get(place["name"], ""), [])
                if (spot := entry.get("center") or entry).get("lat") is not None
                and distance_km(spot["lat"], spot["lon"], place["lat"], place["lon"]) <= MAX_KM_OFF]
        if not near:
            continue
        tags = max(near, key=rank)["tags"]
        website = tags.get("website") or tags.get("contact:website") or ""
        checked = next((tags[key] for key in ("check_date:opening_hours", "opening_hours:check_date", "check_date") if tags.get(key)), "")
        facts[place["name"]] = {
            "hours": tags.get("opening_hours") or ("24/7" if all(_is_street(entry["tags"]) for entry in near) else ""), "website": website if re.match(r"https?://", website) else "",
            "fee": tags.get("charge") or (tags["fee"] if tags.get("fee") in ("yes", "no") else ""),
            "checked": checked[:7] if re.match(r"20\d\d-\d\d", checked) else "",
        }
    return facts


_routing, _last_route = threading.Lock(), [0.0]


def _legs(profile: str, places: list[dict], headers: dict) -> list[dict]:
    with _routing:  # the server asks for one request a second at most
        time.sleep(max(0, _last_route[0] + 1 - time.monotonic()))
        _last_route[0] = time.monotonic()
    spots = ";".join(f'{place["lon"]},{place["lat"]}' for place in places)
    response = requests.get(ROUTE_API.format(profile, spots), params={"overview": "false"}, headers=headers, timeout=TIMEOUT_S)
    response.raise_for_status()
    answer = response.json()
    far = [point["distance"] > MAX_M_TO_ROAD for point in answer["waypoints"]]
    return [{} if far[i] or far[i + 1] else {"minutes": max(1, round(leg["duration"] / 60)), "km": round(leg["distance"] / 1000, 1)}
            for i, leg in enumerate(answer["routes"][0]["legs"])]


def get_route_duration(places: list[dict], headers: dict) -> dict[int, dict]:
    """How long it takes from place i to the next one of the same day, by its number in the list:
    "by" foot, or car when the walk is long. The time by car leaves out traffic."""
    same_day = [i for i in range(len(places) - 1) if places[i]["day"] == places[i + 1]["day"]]
    if not same_day:
        return {}
    walks = _legs("foot", places, headers)
    ways = {i: {"by": "foot", **walks[i]} for i in same_day if walks[i]}
    if any(way["minutes"] > LONG_WALK_MIN for way in ways.values()):
        drives = _legs("car", places, headers)
        for i, way in ways.items():
            if way["minutes"] > LONG_WALK_MIN and drives[i]:
                ways[i] = {"by": "car", **drives[i]}
    return ways


def get_weather_forecast(lat: float, lon: float) -> dict[str, dict]:
    """By date, for the next 16 days: the only ones for which there is a forecast."""
    response = requests.get(FORECAST_API, params={
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": FORECAST_DAYS,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max"}, timeout=TIMEOUT_S)
    response.raise_for_status()
    daily = response.json()["daily"]
    return {date: {"low": round(low), "high": round(high), "rain": rain} for date, low, high, rain in zip(
        daily["time"], daily["temperature_2m_min"], daily["temperature_2m_max"], daily["precipitation_probability_max"])
        if None not in (low, high, rain)}
