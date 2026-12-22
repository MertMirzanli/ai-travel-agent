import os

from supabase import Client, create_client

GUEST = "guest:"  # owner of a trip shared without an account: this and the id of the browser
DEFAULT_RECALL = 3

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


def _for_user(user_id: str) -> list[dict]:
    res = (
        _get_client()
        .table("trips")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at")
        .execute()
    )
    return res.data


def recall_recent_trips(user_id: str, limit: int = DEFAULT_RECALL) -> list[dict]:
    """Long-term memory read: this traveler's own past trips, most recent last."""
    return _for_user(user_id)[-limit:]


def recall_all_trips(user_id: str) -> list[dict]:
    """This traveler's own trips, most recent first, for the My Trips page."""
    return list(reversed(_for_user(user_id)))


def all_known_destinations() -> list[dict]:
    """Every destination anyone has actually planned here (across all
    accounts, but not without one), most-planned first — the index for the Destinations page.

    Grouped case/whitespace-insensitively so "Spain", "spain" and " Spain "
    count as the same destination instead of splintering into separate
    cards; the most common original spelling is used as the display label.
    """
    res = _get_client().table("trips").select("destination,user_id").execute()
    variants_by_key: dict[str, dict[str, int]] = {}
    for row in res.data:
        if row["user_id"].startswith(GUEST):
            continue
        raw = row["destination"].strip()
        key = raw.lower()
        variants = variants_by_key.setdefault(key, {})
        variants[raw] = variants.get(raw, 0) + 1

    results = []
    for variants in variants_by_key.values():
        label = max(variants.items(), key=lambda item: (item[1], len(item[0])))[0]
        results.append({"destination": label, "trip_count": sum(variants.values())})
    return sorted(results, key=lambda row: (-row["trip_count"], row["destination"]))


def has_planned_trip(user_id: str, destination: str) -> bool:
    """Whether this account has actually planned a trip to this destination
    before — used to gate who may leave a destination tip."""
    key = destination.strip().lower()
    return any(trip["destination"].strip().lower() == key for trip in _for_user(user_id))


def remember_trip(user_id: str, destination: str, origin: str, days: int, budget: float,
                   currency: str, interests: list[str], travel_style: str,
                   plan: str = "", travelers: int = 1, start_date: str | None = None,
                   language: str = "en", places: list[dict] | None = None) -> str:
    """Long-term memory write: persists this trip (plan included), scoped to
    the signed-in account, so a future session — this traveler's, on any
    device — can recall it and revisit the full itinerary. Returns its id."""
    res = _get_client().table("trips").insert({
        "user_id": user_id,
        "destination": destination,
        "origin": origin,
        "days": days,
        "budget": budget,
        "currency": currency,
        "interests": interests,
        "travel_style": travel_style,
        "plan": plan,
        "travelers": travelers,
        "start_date": start_date,
        "language": language,
        "places": places or [],
    }).execute()
    return res.data[0]["id"]


def update_trip_plan(user_id: str, trip_id: str, plan: str, places: list[dict] | None = None,
                     days: int | None = None) -> None:
    """Overwrites a saved plan after a refinement; places and days only if given."""
    changes = {"plan": plan}
    if places is not None:
        changes["places"] = places
    if days is not None:
        changes["days"] = days
    _get_client().table("trips").update(changes).eq("id", trip_id).eq("user_id", user_id).execute()


def delete_trip(user_id: str, trip_id: str) -> None:
    _get_client().table("trips").delete().eq("id", trip_id).eq("user_id", user_id).execute()


def claim_trips(guest_id: str, user_id: str) -> int:
    """Moves the trips a visitor shared without an account to the account they have
    just signed in to. The share links keep working. Returns how many were moved."""
    res = _get_client().table("trips").update({"user_id": user_id}).eq("user_id", guest_id).execute()
    return len(res.data)


def get_trip(trip_id: str, viewer: str = "") -> dict | None:
    """One trip for its share link, without the account it belongs to; `mine` says
    whether that is the viewer's. The caller must have checked the link's signature."""
    rows = _get_client().table("trips").select("*").eq("id", trip_id).execute().data
    if not rows:
        return None
    trip = dict(rows[0])
    account = trip.pop("user_id")
    return {**trip, "mine": bool(viewer) and account == viewer}
