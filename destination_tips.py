import base64
import datetime
import json
import os
import uuid
from pathlib import Path

BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
TIPS_FILE = BASE_DIR / "destination_tips.json"
MEDIA_DIR = BASE_DIR / "media"
MAX_ENTRIES_PER_DESTINATION = 50
MAX_PHOTO_BYTES = 5 * 1024 * 1024


def _read_all() -> dict:
    if not TIPS_FILE.exists():
        return {}
    try:
        return json.loads(TIPS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _key(destination: str) -> str:
    return destination.strip().lower()


def get_entries(destination: str) -> list[dict]:
    """Shared memories (text and/or a photo) for this destination, oldest first."""
    return _read_all().get(_key(destination), [])


def save_photo(destination: str, file_bytes: bytes, suffix: str) -> str:
    """Saves an uploaded photo to disk and returns a path relative to this
    file's directory, suitable for passing to read_photo_base64 later."""
    folder = MEDIA_DIR / _key(destination).replace(" ", "_").replace(",", "")
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4()}{suffix}"
    (folder / filename).write_bytes(file_bytes)
    return str((folder / filename).relative_to(BASE_DIR))


def read_photo_base64(photo_path: str) -> str:
    return base64.b64encode((BASE_DIR / photo_path).read_bytes()).decode("ascii")


def add_entry(destination: str, author: str, text: str, verified: bool = False,
              photo_path: str = "") -> None:
    """Adds a shared memory (free text and/or a photo) for a destination.
    `verified` should only be True when the caller has confirmed (via
    memory_store.has_planned_trip) that this account actually planned a trip
    to this destination before — posting is gated on that in the UI, so
    random, uninformed opinions (or photos) can't be added."""
    data = _read_all()
    key = _key(destination)
    entries = data.get(key, [])
    entries.append({
        "id": str(uuid.uuid4()),
        "author": author.strip() or "A traveler",
        "text": text.strip(),
        "photo": photo_path,
        "created_at": datetime.date.today().isoformat(),
        "verified": verified,
    })
    data[key] = entries[-MAX_ENTRIES_PER_DESTINATION:]
    TIPS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
