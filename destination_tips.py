import datetime
import json
import os
import uuid
from pathlib import Path

TIPS_FILE = Path(os.path.dirname(os.path.abspath(__file__))) / "destination_tips.json"
MAX_TIPS_PER_DESTINATION = 50


def _read_all() -> dict:
    if not TIPS_FILE.exists():
        return {}
    try:
        return json.loads(TIPS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _key(destination: str) -> str:
    return destination.strip().lower()


def get_tips(destination: str) -> list[dict]:
    """Tips other travelers left for this destination, oldest first."""
    return _read_all().get(_key(destination), [])


def add_tip(destination: str, author: str, text: str, verified: bool = False) -> None:
    """Adds a short free-text tip for a destination. `verified` should only
    be True when the caller has confirmed (via memory_store.has_planned_trip)
    that this account actually planned a trip to this destination before —
    tips are gated on that in the UI, so random, uninformed opinions can't
    be posted."""
    data = _read_all()
    key = _key(destination)
    tips = data.get(key, [])
    tips.append({
        "id": str(uuid.uuid4()),
        "author": author.strip() or "A traveler",
        "text": text.strip(),
        "created_at": datetime.date.today().isoformat(),
        "verified": verified,
    })
    data[key] = tips[-MAX_TIPS_PER_DESTINATION:]
    TIPS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
