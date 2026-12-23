"""Keeps the agent's conversation about a saved trip in the database, so a plan can still be
changed with its full context after the app restarts."""
from langchain_core.messages import AnyMessage, messages_from_dict, messages_to_dict

from memory_store import _get_client


def save_messages(trip_id: str, messages: list[AnyMessage]) -> None:
    _get_client().table("trip_conversations").upsert({
        "trip_id": trip_id, "messages": messages_to_dict(messages), "updated_at": "now()",
    }).execute()


def load_messages(trip_id: str, user_id: str) -> list[AnyMessage]:
    """The conversation, only for the account the trip belongs to."""
    client = _get_client()
    if not client.table("trips").select("id").eq("id", trip_id).eq("user_id", user_id).execute().data:
        return []
    rows = client.table("trip_conversations").select("messages").eq("trip_id", trip_id).execute().data
    return messages_from_dict(rows[0]["messages"]) if rows else []
