"""Turns a plan into an .ics file with one all-day event per day."""
import datetime
import re
import uuid

from plan_view import day_label, day_slots, split_plan


def _escape(text: str) -> str:
    plain = re.sub(r"[*_`]{1,3}(?=\S)|(?<=\S)[*_`]{1,3}", "", text)
    return plain.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """Lines may be at most 75 bytes; longer ones continue after a space."""
    parts, current = [], ""
    for char in line:
        if len((current + char).encode()) > 73:
            parts.append(current)
            current = ""
        current += char
    return "\r\n ".join([*parts, current])


def plan_to_ics(plan: str, destination: str, start: datetime.date, language: str) -> bytes:
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AI Travel Agent//EN"]
    for number, title, body in split_plan(plan).days:
        day = start + datetime.timedelta(days=number - 1)
        slots = day_slots(body)
        text = "\n".join(f"{name}: {line}" for name, line in slots) or body
        summary = f"{destination}: {title or day_label(number, language)}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uuid.uuid5(uuid.NAMESPACE_URL, f'{destination}/{start}/{number}')}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{day + datetime.timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_escape(summary)}",
            f"DESCRIPTION:{_escape(text)}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return ("\r\n".join(_fold(line) for line in lines) + "\r\n").encode()
