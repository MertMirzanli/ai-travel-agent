"""Links that open one saved plan for anyone who has them.

The link carries the trip's id and a signature made with a server secret, so
changing the id does not open someone else's plan."""
import hashlib
import hmac
import os


def _signature(trip_id: str) -> str:
    secret = os.getenv("SUPABASE_SERVICE_KEY", "")
    if not secret:
        raise RuntimeError("SUPABASE_SERVICE_KEY is not set.")
    return hmac.new(secret.encode(), f"share-plan:{trip_id}".encode(), hashlib.sha256).hexdigest()[:32]


def share_token(trip_id: str) -> str:
    return f"{trip_id}.{_signature(trip_id)}"


def read_share_token(token: str) -> str | None:
    """The trip id in the token, or None if the signature does not match."""
    trip_id, _, signature = token.rpartition(".")
    if trip_id and hmac.compare_digest(signature.encode(), _signature(trip_id).encode()):
        return trip_id
    return None
