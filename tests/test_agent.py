"""
Basic tests for the travel agent's non-LLM pieces (deterministic, fast,
no API key required) plus one real end-to-end smoke test of the LangGraph
agent (skipped automatically if GOOGLE_API_KEY is not set, e.g. on a
machine without Gemini access).

Run with:
    pytest
"""
import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mcp_server
from mcp_server import calculate_travel_budget, get_climate_normals
import memory_store
import destination_tips


class _FakeResult:
    def __init__(self, data):
        self.data = data


class _FakeTable:
    """A tiny in-memory stand-in for a Supabase PostgREST table query, just
    enough of the chainable .select/.eq/.ilike/.order/.insert/.execute()
    surface for memory_store.py and destination_tips.py to run against,
    with no real network or database involved."""

    def __init__(self, rows: list, name: str):
        self._rows = rows
        self._name = name
        self._filters: list[tuple] = []
        self._pending_insert = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, col, value):
        self._filters.append(("eq", col, value))
        return self

    def ilike(self, col, value):
        self._filters.append(("ilike", col, value))
        return self

    def order(self, col):
        self._filters.append(("order", col))
        return self

    def insert(self, row):
        self._pending_insert = dict(row)
        return self

    def execute(self):
        if self._pending_insert is not None:
            row = self._pending_insert
            row.setdefault("created_at", "2026-12-20")
            self._rows.append(row)
            return _FakeResult([row])

        rows = list(self._rows)
        for kind, *args in self._filters:
            if kind == "eq":
                col, value = args
                rows = [r for r in rows if r.get(col) == value]
            elif kind == "ilike":
                col, value = args
                rows = [r for r in rows if str(r.get(col, "")).strip().lower() == value.strip().lower()]
            elif kind == "order":
                (col,) = args
                rows = sorted(rows, key=lambda r: r.get(col) or "")
        return _FakeResult(rows)


class FakeSupabaseClient:
    """Stands in for memory_store/destination_tips's `_get_client()` so
    tests exercise the real query logic without needing SUPABASE_URL/KEY
    or any network access."""

    def __init__(self):
        self._tables: dict[str, list] = {}

    def table(self, name):
        return _FakeTable(self._tables.setdefault(name, []), name)


@pytest.fixture
def fake_supabase(monkeypatch):
    client = FakeSupabaseClient()
    monkeypatch.setattr(memory_store, "_get_client", lambda: client)
    monkeypatch.setattr(destination_tips, "_get_client", lambda: client)
    return client


def test_calculate_travel_budget_within_budget():
    result = calculate_travel_budget(
        accommodation=150, food=150, transport=220, attractions=40, other=40,
        total_budget=600,
    )
    assert result["estimated_total"] == 600
    assert result["remaining_budget"] == 0
    assert result["within_budget"] is True


def test_calculate_travel_budget_over_budget():
    result = calculate_travel_budget(
        accommodation=200, food=200, transport=300, attractions=50, other=50,
        total_budget=600,
    )
    assert result["estimated_total"] == 800
    assert result["remaining_budget"] == -200
    assert result["within_budget"] is False


def test_calculate_travel_budget_rejects_negative_values():
    result = calculate_travel_budget(
        accommodation=-10, food=100, transport=100, attractions=0, other=0,
        total_budget=300,
    )
    assert "error" in result


class _FakeHttpResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def _fake_weather_get(url, params=None, timeout=None):
    if url == mcp_server.GEOCODING_API:
        if params["name"] == "Nowhereistan":
            return _FakeHttpResponse({"results": []})
        return _FakeHttpResponse({"results": [
            {"name": "Testville", "country": "Testland", "latitude": 10.0, "longitude": 20.0},
        ]})
    if url == mcp_server.ARCHIVE_WEATHER_API:
        start = date.fromisoformat(params["start_date"])
        end = date.fromisoformat(params["end_date"])
        days = []
        current = start
        while current <= end:
            days.append(current)
            current += timedelta(days=1)
        return _FakeHttpResponse({"daily": {
            "time": [d.isoformat() for d in days],
            "temperature_2m_max": [25.0] * len(days),
            "temperature_2m_min": [15.0] * len(days),
            "precipitation_sum": [2.0] * len(days),
        }})
    raise AssertionError(f"Unexpected URL requested: {url}")


def test_get_climate_normals_averages_historical_data(monkeypatch):
    monkeypatch.setattr(mcp_server.requests, "get", _fake_weather_get)
    result = get_climate_normals("Testville, Testland", month=6)
    assert result["destination_matched"] == "Testville, Testland"
    assert result["avg_high_c"] == 25.0
    assert result["avg_low_c"] == 15.0
    assert result["avg_daily_precip_mm"] == 2.0
    assert result["sample_days"] > 0


def test_get_climate_normals_handles_unknown_destination(monkeypatch):
    monkeypatch.setattr(mcp_server.requests, "get", _fake_weather_get)
    result = get_climate_normals("Nowhereistan", month=6)
    assert "error" in result


def test_get_climate_normals_rejects_invalid_month_without_network_call(monkeypatch):
    def _unexpected_get(*args, **kwargs):
        raise AssertionError("requests.get should not be called for an invalid month")

    monkeypatch.setattr(mcp_server.requests, "get", _unexpected_get)
    assert "error" in get_climate_normals("Paris, France", month=13)
    assert "error" in get_climate_normals("Paris, France", month=0)


def test_memory_store_round_trip(fake_supabase):
    assert memory_store.recall_recent_trips("user-1") == []

    memory_store.remember_trip(
        "user-1", destination="Lisbon, Portugal", origin="Istanbul, Turkey",
        days=5, budget=600, currency="EUR", interests=["Food", "Culture"],
        travel_style="Budget",
    )
    recalled = memory_store.recall_recent_trips("user-1")
    assert len(recalled) == 1
    assert recalled[0]["destination"] == "Lisbon, Portugal"


def test_memory_store_scopes_trips_per_account(fake_supabase):
    memory_store.remember_trip(
        "user-1", destination="Lisbon, Portugal", origin="Istanbul, Turkey",
        days=5, budget=600, currency="EUR", interests=[], travel_style="Budget",
    )
    memory_store.remember_trip(
        "user-2", destination="Tokyo, Japan", origin="Madrid, Spain",
        days=7, budget=1200, currency="EUR", interests=[], travel_style="Luxury",
    )

    assert [t["destination"] for t in memory_store.recall_all_trips("user-1")] == ["Lisbon, Portugal"]
    assert [t["destination"] for t in memory_store.recall_all_trips("user-2")] == ["Tokyo, Japan"]
    assert memory_store.has_planned_trip("user-1", "Lisbon, Portugal") is True
    assert memory_store.has_planned_trip("user-1", "Tokyo, Japan") is False


def test_memory_store_all_known_destinations_counts_across_accounts(fake_supabase):
    memory_store.remember_trip(
        "user-1", destination="Lisbon, Portugal", origin="Istanbul, Turkey",
        days=5, budget=600, currency="EUR", interests=[], travel_style="Budget",
    )
    memory_store.remember_trip(
        "user-2", destination="Lisbon, Portugal", origin="Madrid, Spain",
        days=3, budget=400, currency="EUR", interests=[], travel_style="Budget",
    )
    memory_store.remember_trip(
        "user-2", destination="Tokyo, Japan", origin="Madrid, Spain",
        days=7, budget=1200, currency="EUR", interests=[], travel_style="Luxury",
    )

    destinations = memory_store.all_known_destinations()
    assert destinations[0] == {"destination": "Lisbon, Portugal", "trip_count": 2}
    assert {"destination": "Tokyo, Japan", "trip_count": 1} in destinations


def test_memory_store_all_known_destinations_groups_by_case(fake_supabase):
    memory_store.remember_trip(
        "user-1", destination="spain", origin="Istanbul, Turkey",
        days=5, budget=600, currency="EUR", interests=[], travel_style="Budget",
    )
    memory_store.remember_trip(
        "user-2", destination="Spain", origin="Madrid, Spain",
        days=3, budget=400, currency="EUR", interests=[], travel_style="Budget",
    )
    memory_store.remember_trip(
        "user-3", destination=" Spain ", origin="Madrid, Spain",
        days=3, budget=400, currency="EUR", interests=[], travel_style="Budget",
    )

    destinations = memory_store.all_known_destinations()
    assert destinations == [{"destination": "Spain", "trip_count": 3}]


def test_destination_tips_gate_by_planned_trip(fake_supabase):
    assert destination_tips.get_entries("Lisbon, Portugal") == []

    destination_tips.add_entry(
        "Lisbon, Portugal", author="Mert", text="Try the custard tarts.", verified=True,
    )
    entries = destination_tips.get_entries("Lisbon, Portugal")
    assert len(entries) == 1
    assert entries[0]["verified"] is True
    assert entries[0]["text"] == "Try the custard tarts."


@pytest.mark.skipif(not os.getenv("GOOGLE_API_KEY"), reason="requires a real GOOGLE_API_KEY")
def test_agent_end_to_end_smoke():
    """Full smoke test: the LangGraph agent should call the MCP budget tool
    and return a non-empty plan within the step limit, for real."""
    from agent import generate_travel_plan

    result = generate_travel_plan(
        destination="Vienna, Austria", days=3, budget=400,
        interests=["Food"], travel_style="Budget", currency="EUR",
        origin="Istanbul, Turkey",
    )
    assert result.plan
    assert any(step["node"] == "tool" for step in result.steps)
