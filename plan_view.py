"""Turns the agent's Markdown plan into parts the UI can lay out."""
import datetime
import re
from dataclasses import dataclass, field

DAY_HEADING = re.compile(
    r"^#{2,4}\s*\**\s*(?:(?:Day|Gün)\s+(\d+)|(\d+)\.\s*Gün)\b\**\s*[:\-–—]?\s*(.*?)\**\s*$",
    re.IGNORECASE,
)
SECTION_HEADING = re.compile(r"^#{1,2}\s+\S")
SLOT = re.compile(r"^\s*[-*+]\s+\*\*(.+?)\*\*\s*:?\s*(.*)$")
TOTAL_ROW = re.compile(r"\b(?:total|remaining|budget|per person|toplam|kalan|bütçe|kişi başı)\b", re.IGNORECASE)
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


def split_title(overview: str) -> tuple[str, str]:
    """The plan's "# " title and the text below it."""
    first, _, rest = overview.partition("\n")
    return (first[2:].strip(" *"), rest.strip()) if first.startswith("# ") else ("", overview)


def day_slots(body: str) -> list[tuple[str, str]]:
    """The (part of the day, text) pairs of a day, or [] when the day is written
    some other way, as in trips planned before this format existed."""
    slots: list[tuple[str, str]] = []
    for line in body.splitlines():
        match = SLOT.match(line)
        if match:
            slots.append((match[1].strip(" :"), match[2].strip()))
        elif line.strip():
            if not slots or re.match(r"^\s*(?:[-*+#|>]|\d+\.)", line):
                return []
            slots[-1] = (slots[-1][0], f"{slots[-1][1]} {line.strip()}")
    return slots if len(slots) > 1 and all(text and len(label) <= 24 for label, text in slots) else []


def split_sections(extras: str) -> list[tuple[str, str]]:
    """The "## " sections after the last day, as (heading, text)."""
    sections: list[tuple[str, list[str]]] = []
    for line in extras.splitlines():
        if SECTION_HEADING.match(line):
            sections.append((line.lstrip("# ").strip(" *"), []))
        elif sections:
            sections[-1][1].append(line)
    return [(title, "\n".join(lines).strip()) for title, lines in sections]


@dataclass
class Budget:
    items: list[tuple[str, str, float]]  # category, amount as written, amount
    totals: list[tuple[str, str]]
    note: str  # whatever the section says outside its table


def _amount(text: str) -> float | None:
    match = re.search(r"\d[\d.,]*", text.replace("\u00a0", "").replace(" ", ""))
    if not match:
        return None
    number = match[0].rstrip(".,")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", number):  # 1.500 or 1,500
        return float(re.sub(r"[.,]", "", number))
    whole, separator, cents = re.match(r"^(.*?)(?:([.,])(\d{1,2}))?$", number).groups()
    return float(re.sub(r"[.,]", "", whole) + (f".{cents}" if separator else ""))


# "- **Transport:** 275 EUR"
BUDGET_LINE = re.compile(r"^\s*(?:[-*+]\s+)?\**([^:*|]+?)\**\s*:[\s*]*([-−]?\s*\d[\d.,\s]*(?:[A-Z]{3}|[€$£₺])?)[\s*]*$")


def _table_from_lines(section: str) -> str:
    """The model sometimes lists the budget line by line instead of in a table.
    Without two amounts and a total it isn't a budget, and stays as it is."""
    lines = section.splitlines()
    rows = [match.groups() for match in map(BUDGET_LINE.match, lines) if match]
    if "|" in section or len(rows) < 3 or not any(TOTAL_ROW.search(name) for name, _ in rows):
        return section
    rest = [line for line in lines if not BUDGET_LINE.match(line)]
    return "\n".join(["| | |", "|---|---|", *(f"| {name} | {amount.strip()} |" for name, amount in rows), "", *rest])


def read_budget(section: str) -> Budget | None:
    """Reads the budget so it can be drawn as bars. None if it isn't in the
    expected shape, in which case the text is shown as it is."""
    rows, note = [], []
    for line in _table_from_lines(section).splitlines():
        if line.lstrip().startswith("|"):
            rows.append([cell.strip().replace("**", "") for cell in line.strip().strip("|").split("|")])
        else:
            note.append(line)
    items, totals = [], []
    for row in rows[2:]:  # after the header and the rule below it
        amount = _amount(row[1]) if len(row) == 2 else None
        if amount is None:
            return None
        written = re.sub(r"(?<=\d)[.,]00?(?!\d)", "", row[1])  # 200.0 EUR -> 200 EUR
        if TOTAL_ROW.search(row[0]):
            totals.append((row[0], written))
        else:
            items.append((row[0], written, amount))
    return Budget(items, totals, _clean(note)) if items else None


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
