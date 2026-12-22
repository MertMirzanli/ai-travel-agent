"""Turns the agent's Markdown plan into parts the UI can lay out."""
import datetime
import re
from dataclasses import dataclass, field

DAY_HEADING = re.compile(
    r"^#{2,4}\s*\**\s*(?:(?:Day|Gün)\s+(\d+)|(\d+)\.\s*Gün)\b\**\s*[:\-–—]?\s*(.*?)\**\s*$",
    re.IGNORECASE,
)
SECTION_HEADING = re.compile(r"^#{1,2}\s+\S")
RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


@dataclass
class PlanParts:
    overview: str = ""
    days: list[tuple[int, str, str]] = field(default_factory=list)
    extras: str = ""


def return_date(start: datetime.date, days: int) -> datetime.date:
    """The last day of the trip: a 5-day trip covers 5 calendar days, so 4 nights."""
    return start + datetime.timedelta(days=days - 1)


def _clean(lines: list[str]) -> str:
    return "\n".join(line for line in lines if not RULE.match(line)).strip()


def split_plan(markdown: str) -> PlanParts:
    overview, extras, days = [], [], []
    current = overview
    for line in markdown.splitlines():
        match = DAY_HEADING.match(line)
        if match:
            body: list[str] = []
            days.append((int(match[1] or match[2]), match[3].strip(), body))
            current = body
        elif days and current is not extras and SECTION_HEADING.match(line):
            current = extras
            current.append(line)
        else:
            current.append(line)

    # Drops a bare "Day-by-Day Itinerary" heading left hanging before day 1.
    while days and overview and (not overview[-1].strip() or RULE.match(overview[-1])
                                 or re.match(r"^#{2,6}\s", overview[-1])):
        overview.pop()
    return PlanParts(_clean(overview), [(n, title, _clean(body)) for n, title, body in days], _clean(extras))


def day_label(number: int, language: str) -> str:
    return f"{number}. Gün" if language == "tr" else f"Day {number}"


def localize_plan(markdown: str, language: str) -> str:
    """The prompt asks for 'Day N' headings in every language so they stay
    parseable; exported files should still read naturally."""
    def rename(line: str) -> str:
        match = DAY_HEADING.match(line)
        if not match:
            return line
        label = day_label(int(match[1] or match[2]), language)
        return f"## {label}: {match[3].strip()}" if match[3].strip() else f"## {label}"

    return "\n".join(rename(line) for line in markdown.splitlines())
