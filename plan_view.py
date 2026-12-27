"""Turns the agent's Markdown plan into parts the UI can lay out."""
import datetime
import re
import unicodedata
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


# Which days a request names. The patterns see text without accents and capitals.
_ORDINALS = {word: number for number, words in enumerate((
    "birinci first ilk", "ikinci second", "ucuncu third", "dorduncu fourth", "besinci fifth", "altinci sixth",
    "yedinci seventh", "sekizinci eighth", "dokuzuncu ninth", "onuncu tenth"), 1) for word in words.split()}
_LAST = ("son", "last", "final")
_WORD = "|".join([*_ORDINALS, *_LAST])
_AND = r"\s*(?:,|-|–|\bve\b|\band\b|\bto\b|&)\s*"
_NTH = r"(?:\.|['’]?[iu]?nc[iu]|st\b|nd\b|rd\b|th\b)"
_NAMED_DAYS = (
    re.compile(rf"((?:\b\d{{1,2}}{_NTH}?{_AND})*\b\d{{1,2}}){_NTH}\s*(?:gun|day)"),  # "2. gün", "2 ve 3. gün", "2nd day"
    re.compile(rf"\bdays?\s+((?:\d{{1,2}}{_AND})*\d{{1,2}})\b"),  # "day 2", "days 2-4"
    re.compile(rf"\b((?:(?:{_WORD}){_AND})*(?:{_WORD}))\s+(?:gun|day)"),  # "ikinci gün", "last day"
)
_OTHERS_STAY = re.compile(
    r"(?:diger|obur|oteki|kalan)\s+(?:gun|yer|kisim)\w*[^.,;]*?"
    r"(?:ayni(?:\s+kal\w*)?|kalsin\w*|dokunma\w*|degistirme(?:den|yin)?\b|degisme(?:sin|den)\w*|koru\w*|bozma\w*)"
    r"|(?:keep|leave)\s+(?:all\s+)?(?:the\s+)?(?:other|rest)\b[^.;,]*?(?:same|unchanged|alone|as (?:it|they) (?:is|are))"
    r"|(?:don.?t|do not|without)\s+(?:chang|touch)\w*\s+(?:the\s+)?(?:other|rest)\b(?:\s+(?:days?|of\s+the\s+\w+))?")
# Wishes that reach further than the days they name: the hotel, the journey, "the first two days", "all except day 2".
_WHOLE_TRIP = re.compile(
    r"\b(?:ilk|son|first|last)\s+(?:\d+|iki|uc|dort|bes|birkac|two|three|four|five|few)\s+(?:gun|day)"
    r"|\b(?:her|butun|tum|hepsi\w*|diger\w*|obur\w*|oteki\w*|kalan\w*|all|every|each|others?|rest|whole|entire)\b"
    r"|\bharic|\bdisinda|\bdokunma|\bdegistirme(?:den|yin)?\b|\bkalsin|\bayni\b|\bexcept|\bkeep\b|\bleave\b|\bdon.?t\b|\bdo not\b"
    r"|\botel|\bkonakla|\bhotel|\baccommodat|\bucus|\bucak|\bflight|\bbutce|\bbudget|\btoplam|\btotal")


def named_days(request: str, days: int) -> set[int]:
    """The days a change is about, or nothing when it may concern the whole trip."""
    if "\n" in request:  # the wishes of several friends
        return set()
    text = unicodedata.normalize("NFKD", request.replace("ı", "i").replace("İ", "i"))
    text = _OTHERS_STAY.sub(" ", "".join(c for c in text if not unicodedata.combining(c)).casefold())
    if _WHOLE_TRIP.search(text):
        return set()
    named: set[int] = set()
    for pattern in _NAMED_DAYS:
        for match in pattern.finditer(text):
            found = [int(word) if word.isdigit() else days if word in _LAST else _ORDINALS[word]
                     for word in re.findall(rf"\d+|\b(?:{_WORD})\b", match[1])]
            if len(found) == 2 and re.search(r"[-–]|\bto\b", match[1]):
                found = list(range(found[0], found[1] + 1))
            named.update(found)
    return named & set(range(1, days + 1))


def _blocks(markdown: str) -> list[tuple[int | None, str]]:
    """The plan in pieces: a number for each day, None for what stands before and after them."""
    pieces: list[tuple[int | None, list[str]]] = [(None, [])]
    for line in markdown.splitlines():
        match = DAY_HEADING.match(line)
        if match:
            pieces.append((int(match[1] or match[2]), []))
        elif pieces[-1][0] is not None and SECTION_HEADING.match(line):
            pieces.append((None, []))
        pieces[-1][1].append(line)
    return [(number, "\n".join(lines).strip()) for number, lines in pieces]


def keep_days(old: str, new: str, changed: set[int]) -> str | None:
    """The new plan with every day that is not in `changed` copied from the old one.
    None if the two plans do not have the same days."""
    before, after = _blocks(old), _blocks(new)
    days = {number: text for number, text in before if number}
    if not days or [n for n, _ in before if n] != [n for n, _ in after if n]:
        return None
    return "\n\n".join(text for text in (
        days[number] if number and number not in changed else text for number, text in after) if text)
