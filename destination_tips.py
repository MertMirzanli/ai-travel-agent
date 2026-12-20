import os
import uuid

from supabase import Client, create_client

PHOTOS_BUCKET = "destination-photos"
MAX_PHOTO_BYTES = 5 * 1024 * 1024

_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_KEY")
        if not url or not key:
            raise RuntimeError(
                "SUPABASE_URL / SUPABASE_SERVICE_KEY are not set. See .env.example."
            )
        _client = create_client(url, key)
    return _client


def _key(destination: str) -> str:
    return destination.strip().lower()


def get_entries(destination: str) -> list[dict]:
    """Shared memories (text and/or a photo) for this destination, oldest first."""
    res = (
        _get_client()
        .table("destination_entries")
        .select("*")
        .ilike("destination", destination.strip())
        .order("created_at")
        .execute()
    )
    return res.data


def save_photo(destination: str, file_bytes: bytes, suffix: str) -> str:
    """Uploads a photo to Supabase Storage and returns its public URL."""
    folder = _key(destination).replace(" ", "_").replace(",", "")
    path = f"{folder}/{uuid.uuid4()}{suffix}"
    content_type = f"image/{suffix.lstrip('.').lower() or 'jpeg'}"
    if content_type == "image/jpg":
        content_type = "image/jpeg"
    storage = _get_client().storage.from_(PHOTOS_BUCKET)
    storage.upload(path, file_bytes, {"content-type": content_type})
    return storage.get_public_url(path)


def add_entry(destination: str, author: str, text: str, verified: bool = False,
              photo_url: str = "") -> None:
    """Adds a shared memory (free text and/or a photo) for a destination.
    `verified` should only be True when the caller has confirmed (via
    memory_store.has_planned_trip) that this account actually planned a trip
    to this destination before — posting is gated on that in the UI, so
    random, uninformed opinions (or photos) can't be added."""
    _get_client().table("destination_entries").insert({
        "destination": destination,
        "author": author.strip() or "A traveler",
        "text": text.strip(),
        "photo_url": photo_url,
        "verified": verified,
    }).execute()
