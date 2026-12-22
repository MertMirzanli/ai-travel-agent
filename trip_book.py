"""Lays a plan out as the pages of a book: a cover, one page per day, and the budget with the tips."""
import datetime
import re

from i18n import format_day
from plan_view import Budget, day_label, day_slots, split_plan, split_sections, split_title


def _plain(text: str) -> str:
    """The book is drawn by our own script, which shows text and no Markdown."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return " ".join(re.sub(r"\*\*|__|`|^\s*(?:[-*+#>]+|\d+\.)\s+", "", text, flags=re.MULTILINE).split())


def _lines(body: str) -> list[dict]:
    """The text as (heading, text) pairs, without headings when it has none."""
    pairs = day_slots(body) or [("", line) for line in body.splitlines() if line.strip()]
    return [{"name": _plain(name), "text": _plain(line)} for name, line in pairs]


def _photo(photo: dict | None) -> dict | None:
    if not photo:
        return None
    credit = photo["author"] + (f', {photo["license"]}' if photo["license"] else "")
    return {"url": photo["url"], "credit": credit, "source": photo["source"]}


def book_pages(trip: dict, language: str, sights: dict, intros: dict, cover: dict | None,
               budgets: list[Budget | None]) -> dict:
    """What the book shows. `sights` and `intros` are keyed by the places' names."""
    parts = split_plan(trip["plan"])
    title, overview = split_title(parts.overview)
    days = []
    for number, day_title, body in parts.days:
        stops = []
        for place in trip["places"]:
            if place["day"] == number:
                intro = intros.get(place["name"], {})
                stops.append({
                    "name": intro.get("name") or place["name"], "lat": place["lat"], "lon": place["lon"],
                    "text": intro.get("text", ""), "url": intro.get("url", ""),
                    "photo": _photo(sights.get(place["name"])),
                })
        when = day_label(number, language)
        if trip["start_date"]:
            when += f', {format_day(language, trip["start_date"] + datetime.timedelta(days=number - 1))}'
        days.append({
            "label": day_label(number, language), "number": number, "when": when, "title": _plain(day_title),
            "slots": _lines(body), "stops": stops, "photo": next((s["photo"] for s in stops if s["photo"]), None),
        })
    tips = [
        {"title": _plain(heading), "lines": _lines(body)}
        for (heading, body), budget in zip(split_sections(parts.extras), budgets) if not budget
    ]
    return {"title": _plain(title), "overview": _plain(overview), "cover": _photo(cover), "days": days, "tips": tips}
