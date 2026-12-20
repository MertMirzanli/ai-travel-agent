import datetime
import json
import os
import uuid
from pathlib import Path

MEMORY_FILE = Path(os.path.dirname(os.path.abspath(__file__))) / "travel_memory.json"
MAX_ENTRIES = 500
DEFAULT_RECALL = 3


def _read_all() -> list[dict]:
    if not MEMORY_FILE.exists():
        return []
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _for_user(user_id: str) -> list[dict]:
    return [trip for trip in _read_all() if trip.get("user_id") == user_id]


def recall_recent_trips(user_id: str, limit: int = DEFAULT_RECALL) -> list[dict]:
    """Long-term memory read: this traveler's own past trips, most recent last."""
    return _for_user(user_id)[-limit:]


def recall_all_trips(user_id: str) -> list[dict]:
    """This traveler's own trips, most recent first, for the My Trips page."""
    return list(reversed(_for_user(user_id)))


def all_known_destinations() -> list[dict]:
    """Every destination anyone has actually planned here (across all
    accounts), most-planned first — the index for the Destinations page."""
    counts: dict[str, int] = {}
    for trip in _read_all():
        counts[trip["destination"]] = counts.get(trip["destination"], 0) + 1
    return sorted(
        ({"destination": d, "trip_count": c} for d, c in counts.items()),
        key=lambda row: (-row["trip_count"], row["destination"]),
    )


def has_planned_trip(user_id: str, destination: str) -> bool:
    """Whether this account has actually planned a trip to this destination
    before — used to gate who may leave a destination tip."""
    key = destination.strip().lower()
    return any(trip["destination"].strip().lower() == key for trip in _for_user(user_id))


def remember_trip(user_id: str, destination: str, origin: str, days: int, budget: float,
                   currency: str, interests: list[str], travel_style: str,
                   plan: str = "") -> None:
    """Long-term memory write: persists this trip (plan included), scoped to
    the signed-in account, so a future session — this traveler's, on any
    device — can recall it and revisit the full itinerary."""
    entries = _read_all()
    entries.append({
        "id": str(uuid.uuid4()),
        "user_id": user_id,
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
