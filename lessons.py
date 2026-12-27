"""What the team has learned: one lesson per kind of problem, with how often the problem came
back since. Kept in the database (migrations/004_agent_lessons.sql), or in a local file when that
table is not there. LESSONS_FILE names a file to use instead of the database."""
import json
import logging
import os
import threading
from pathlib import Path

from memory_store import _get_client

logger = logging.getLogger(__name__)

TABLE = "agent_lessons"
FILE = Path(__file__).resolve().parent / "lessons.json"
MAX_LENGTH = 240
_lock = threading.Lock()
# What the team learned on the eight learning trips of evals/compare.py. A new installation starts
# with these, because the team without lessons did not plan better than one agent.
START = {
    "outline_unknown": {"kind": "outline_unknown", "agent": "coordinator", "version": 1, "runs": 0, "failures": 0,
        "lesson": "Verify that every selected location exists under its exact name before including it in the plan"
                  " to ensure seamless route lookup."},
    "outline_closed": {"kind": "outline_closed", "agent": "coordinator", "version": 1, "runs": 0, "failures": 0,
        "lesson": "Always verify operating days and hours for every attraction before including it in the daily "
                  "schedule to prevent routing conflicts and closures."}
}


def _file() -> Path:
    return Path(os.getenv("LESSONS_FILE") or FILE)


def _read_file() -> dict[str, dict]:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load() -> dict[str, dict]:
    """By kind: agent, lesson, version, runs and failures since this version."""
    if not os.getenv("LESSONS_FILE"):
        try:
            return {row["kind"]: row for row in _get_client().table(TABLE).select("*").execute().data} or START
        except Exception as exc:  # noqa: BLE001 - a plan is fine without lessons
            logger.info("The lessons are not in the database: %s", type(exc).__name__)
    return _read_file() or START


def updated(known: dict[str, dict], found: set[str], new: dict[str, tuple[str, str]]) -> dict[str, dict]:
    """The lessons after one trip. A lesson that did not prevent its problem is replaced by the
    new one, and counting starts again."""
    changed = {}
    for kind, row in known.items():
        changed[kind] = {**row, "runs": row["runs"] + 1, "failures": row["failures"] + (kind in found)}
    for kind, (owner, text) in new.items():
        changed[kind] = {"kind": kind, "agent": owner, "lesson": text, "runs": 0, "failures": 0,
                         "version": known.get(kind, {}).get("version", 0) + 1}
    return changed


def record(known: dict[str, dict], found: set[str], new: dict[str, tuple[str, str]]) -> None:
    """`known` are the lessons this trip was planned with."""
    if not known and not new:
        return
    if not os.getenv("LESSONS_FILE"):
        try:
            _get_client().table(TABLE).upsert(list(updated(known, found, new).values())).execute()
            return
        except Exception as exc:  # noqa: BLE001
            logger.info("Could not store the lessons in the database: %s", type(exc).__name__)
    with _lock:
        now = _read_file()  # another trip may have finished in the meantime
        rows = updated({kind: now.get(kind, row) for kind, row in known.items()}, found, new)
        try:
            _file().write_text(json.dumps({**now, **rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not store the lessons: %s", exc)
