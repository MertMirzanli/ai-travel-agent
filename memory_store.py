import datetime
import json
import os
import uuid
from pathlib import Path

MEMORY_FILE = Path(os.path.dirname(os.path.abspath(__file__))) / "travel_memory.json"
MAX_ENTRIES = 20
DEFAULT_RECALL = 3


def _read_all() -> list[dict]:
    if not MEMORY_FILE.exists():
        return []
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def recall_recent_trips(limit: int = DEFAULT_RECALL) -> list[dict]:
    """Long-term memory read: past trips this traveler has planned before."""
    return _read_all()[-limit:]


def recall_all_trips() -> list[dict]:
    """All stored trips, most recent first, for the My Trips page."""
    return list(reversed(_read_all()))


def remember_trip(destination: str, origin: str, days: int, budget: float,
                   currency: str, interests: list[str], travel_style: str,
                   plan: str = "") -> None:
    """Long-term memory write: persists this trip (plan included) to disk so a
    future session (a new Streamlit run, possibly days later) can recall it
    and revisit the full itinerary from the My Trips page."""
    entries = _read_all()
    entries.append({
        "id": str(uuid.uuid4()),
        "created_at": datetime.date.today().isoformat(),
        "destination": destination,
        "origin": origin,
        "days": days,
        "budget": budget,
        "currency": currency,
        "interests": interests,
        "travel_style": travel_style,
        "plan": plan,
    })
    entries = entries[-MAX_ENTRIES:]
    MEMORY_FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
