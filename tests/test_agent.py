"""
Basic tests for the travel agent's non-LLM pieces (deterministic, fast,
no API key required) plus one real end-to-end smoke test of the LangGraph
agent (skipped automatically if GOOGLE_API_KEY is not set, e.g. on a
machine without Gemini access).

Run with:
    pytest
"""
import datetime
import asyncio
import json
import os
import sys
from datetime import date, timedelta

import pytest
import requests
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mcp_server
from mcp_server import calculate_travel_budget, get_climate_normals
import memory_store
import destination_tips
import agent
from calendar_export import plan_to_ics
from cities import city_suggestions
from links import booking_hotels_link, google_flights_link, map_link
from sharing import read_share_token, share_token
from pdf_export import plan_to_pdf
import opinions
import photos
import ticket_prices
import travel_guide
import venues
from plan_check import find_problems
from plan_view import day_slots, keep_days, localize_plan, named_days, read_budget, return_date, split_plan, split_sections, split_title
from trip_book import book_pages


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
        self._pending_update = None
        self._pending_delete = False

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, col, value):
        self._filters.append(("eq", col, value))
        return self

    def ilike(self, col, value):
        self._filters.append(("ilike", col, value))
        return self

    def in_(self, col, values):
        self._filters.append(("in", col, values))
        return self

    def order(self, col):
        self._filters.append(("order", col))
        return self

    def insert(self, row):
        self._pending_insert = dict(row)
        return self

    def upsert(self, row, on_conflict):
        keys = on_conflict.split(",")
        self._rows[:] = [r for r in self._rows if any(r[key] != row[key] for key in keys)]
        return self.insert(row)

    def update(self, changes):
        self._pending_update = dict(changes)
        return self

    def delete(self):
        self._pending_delete = True
        return self

    def execute(self):
        if self._pending_insert is not None:
            row = self._pending_insert
            row.setdefault("created_at", "2026-12-20")
            row.setdefault("id", f"id-{len(self._rows) + 1}")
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
            elif kind == "in":
                col, values = args
                rows = [r for r in rows if r.get(col) in values]
            elif kind == "order":
                (col,) = args
                rows = sorted(rows, key=lambda r: r.get(col) or "")
        if self._pending_update is not None:
            for row in rows:
                row.update(self._pending_update)
        if self._pending_delete:
            self._rows[:] = [r for r in self._rows if not any(r is hit for hit in rows)]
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


def _budget(**changes):
    return calculate_travel_budget(**{
        "return_ticket_per_person": 200, "local_transport_per_person_per_day": 5, "room_per_night": 60,
        "food_per_person_per_day": 30, "attractions_per_person": 40, "other_total": 35,
        "travelers": 1, "days": 5, "total_budget": 700,
        "prices_currency": "EUR", "budget_currency": "EUR", **changes,
    })


def test_calculate_travel_budget_within_budget():
    result = _budget()
    assert result["breakdown"] == {"transport": 225, "accommodation": 240, "food": 150, "attractions": 40, "other": 35}
    assert (result["estimated_total"], result["remaining_budget"], result["within_budget"]) == (690, 10, True)
    assert "what_to_do" not in result


def test_calculate_travel_budget_counts_every_traveler_and_room():
    result = _budget(travelers=3)
    assert result["breakdown"]["transport"] == 675
    assert result["breakdown"]["accommodation"] == 480  # two double rooms, four nights
    assert result["within_budget"] is False
    assert result["remaining_budget"] == 700 - result["estimated_total"]
    assert str(-result["remaining_budget"]) in result["what_to_do"]


def test_calculate_travel_budget_rejects_impossible_values():
    assert "error" in _budget(room_per_night=-10)
    assert "error" in _budget(travelers=0)


def test_calculate_travel_budget_rejects_prices_in_another_currency():
    assert "Convert" in _budget(prices_currency="TRY")["error"]


class _FakeHttpResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def _fake_weather_get(url, params=None, timeout=None, headers=None):
    if url == mcp_server.WIKIPEDIA_API:
        pages = [{"title": "Cappadocia", "coordinates": [{"lat": 38.6, "lon": 34.9}]}]
        return _FakeHttpResponse({"query": {"pages": [p for p in pages if p["title"] == params["titles"]]}})
    if url == mcp_server.GEOCODING_API:
        if params["name"] == "Nowhereistan":
            return _FakeHttpResponse({"results": []})
        if params["name"] == "Cappadocia":
            return _FakeHttpResponse({"results": [
                {"name": "Cappadocia", "country": "Italy", "latitude": 42.0, "longitude": 13.3, "population": 500},
            ]})
        return _FakeHttpResponse({"results": [
            {"name": "Téstville", "country": "Elsewhere", "population": 90000, "latitude": 1.0, "longitude": 2.0},
            {"name": "Testville", "country": "Testland", "population": 90000, "latitude": 10.0, "longitude": 20.0},
            {"name": "Testville", "country": "Farland", "population": 90000, "latitude": 30.0, "longitude": 40.0},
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


def test_geocode_prefers_exact_spelling_then_the_named_country(monkeypatch):
    monkeypatch.setattr(mcp_server.requests, "get", _fake_weather_get)
    assert mcp_server._geocode("Testville")["country"] == "Testland"
    assert mcp_server._geocode("Testville, Farland")["country"] == "Farland"
    assert mcp_server._geocode("Testville, Somewhere")["country"] == "Testland"
    assert mcp_server._geocode("Cappadocia")["latitude"] == 38.6  # the region, not the Italian village
    assert mcp_server._geocode("Cappadocia, Italy")["latitude"] == 42.0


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


def _save(user_id="user-1", destination="Lisbon, Portugal", **extra):
    return memory_store.remember_trip(
        user_id, destination=destination, origin="Istanbul, Turkey", days=2, budget=600,
        currency="EUR", interests=[], travel_style="Budget", plan="old plan", **extra,
    )


def test_update_and_delete_only_touch_the_owners_trip(fake_supabase):
    trip_id = _save(places=[{"day": 1, "name": "Belem Tower", "lat": 38.69, "lon": -9.21}])

    memory_store.update_trip_plan("someone-else", trip_id, "stolen")
    memory_store.delete_trip("someone-else", trip_id)
    assert memory_store.recall_all_trips("user-1")[0]["plan"] == "old plan"

    memory_store.update_trip_plan("user-1", trip_id, "new plan")
    row = memory_store.recall_all_trips("user-1")[0]
    assert row["plan"] == "new plan"
    assert row["places"][0]["name"] == "Belem Tower"

    other_id = _save(destination="Tokyo, Japan")
    memory_store.delete_trip("user-1", trip_id)
    assert [t["id"] for t in memory_store.recall_all_trips("user-1")] == [other_id]


PLAN = """# Lisbon in 2 Days

A short overview.

---

### Day-by-Day Itinerary

## Day 1: Old Town
- **Morning:** Castle

## **Day 2 - Belem**
* Tower

## Estimated Budget
| Category | Cost |
|---|---|
| Food | 100 EUR |

## Practical Travel Tips
### Weather
Day 1 may be rainy.
"""


def test_split_plan_separates_overview_days_and_extras():
    parts = split_plan(PLAN)
    assert parts.overview == "# Lisbon in 2 Days\n\nA short overview."
    assert [(n, title) for n, title, _ in parts.days] == [(1, "Old Town"), (2, "Belem")]
    assert parts.days[0][2] == "- **Morning:** Castle"
    assert parts.extras.startswith("## Estimated Budget")
    assert "Day 1 may be rainy." in parts.extras


def test_split_plan_keeps_text_it_cannot_split():
    assert split_plan("Just some text").overview == "Just some text"
    assert split_plan("Just some text").days == []


def test_localize_plan_translates_day_headings_only():
    localized = localize_plan(PLAN, "tr")
    assert "## 1. Gün: Old Town" in localized
    assert "Day 1 may be rainy." in localized


def test_day_slots_join_wrapped_lines_and_reject_other_formats():
    body = "- **Morning:** Senso-ji\ntemple.\n- **Afternoon:** Ueno.\n- **Evening:** Akihabara."
    assert day_slots(body) == [("Morning", "Senso-ji temple."), ("Afternoon", "Ueno."), ("Evening", "Akihabara.")]
    assert day_slots("- St. Stephen's Cathedral\n- Lunch nearby") == []
    assert day_slots("") == []


def test_split_title():
    assert split_title("# Tokyo\n\nFive days.") == ("Tokyo", "Five days.")
    assert split_title("Five days.") == ("", "Five days.")


def test_read_budget_reads_amounts_as_people_write_them():
    budget = read_budget(
        "| Kategori | Tutar |\n|---|---|\n| Konaklama | 1.500 EUR |\n| Yeme-İçme | 200.0 EUR |\n"
        "| Ulaşım | 1,250.50 EUR |\n| **Toplam** | **2.950 EUR** |\n| Kalan Bütçe | 0 EUR |\n\nTahmindir."
    )
    assert [amount for _, _, amount in budget.items] == [1500, 200, 1250.5]
    assert budget.items[1][1] == "200 EUR"
    assert budget.totals == [("Toplam", "2.950 EUR"), ("Kalan Bütçe", "0 EUR")]
    assert budget.note == "Tahmindir."


def test_read_budget_also_reads_a_list():
    for line in ("- **{}:** {}", "* {}: **{}**", "{}: {}"):
        rows = [("Ulaşım", "275 EUR"), ("Yeme-İçme", "1.250 EUR"), ("Toplam", "1.525 EUR"), ("Kalan", "-115 EUR")]
        budget = read_budget("\n".join(line.format(*row) for row in rows) + "\n\nTahmindir.")
        assert [(name, amount) for name, _, amount in budget.items] == [("Ulaşım", 275), ("Yeme-İçme", 1250)]
        assert [name for name, _ in budget.totals] == ["Toplam", "Kalan"] and budget.note == "Tahmindir."
    assert read_budget("- **Metro:** 2 EUR\n- **Taksi:** 20 EUR\n- **Hava:** 14 derece") is None


def test_read_budget_gives_up_on_unexpected_tables():
    assert read_budget("About 500 EUR in total.") is None
    assert read_budget("| A | B | C |\n|---|---|---|\n| Food | 100 | EUR |") is None
    assert read_budget("| A | B |\n|---|---|\n| Food | varies |") is None


def test_sample_trip_fills_every_part_of_the_plan_page():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_trip.json")
    with open(path, encoding="utf-8") as file:
        samples = json.load(file)
    for language in ("en", "tr"):
        parts = split_plan(samples[language]["plan"])
        assert len(parts.days) == 5
        assert all(len(day_slots(body)) == 3 for _, _, body in parts.days)
        [budget] = filter(None, (read_budget(text) for _, text in split_sections(parts.extras)))
        assert len(budget.items) == 5
        assert sum(amount for _, _, amount in budget.items) <= 2000  # the example's budget


def test_city_photos_resolve_turkish_names_and_skip_non_places(monkeypatch):
    def page(title, file, at):
        return {"title": title, "pageimage": file, "thumbnail": {"source": f"https://img/{file}?x=1"},
                **({"coordinates": [{"lat": at[0], "lon": at[1]}]} if at else {})}

    def fake_query(api, titles, **params):
        if api == photos.TURKISH_WIKIPEDIA_API:
            return {"pages": [{"title": "Atina", "langlinks": [{"title": "Athens"}], "coordinates": [{}]}]}
        if api == photos.COMMONS_API:
            raise photos.requests.RequestException("429")
        known = [page("Athens", "Athens.jpg", (38, 24)), page("Mercury", "Mercury.jpg", None),
                 page("Oslo", "Oslo_montage.jpg", (60, 11))]
        return {"pages": [p for p in known if p["title"] in titles]}

    monkeypatch.setattr(photos, "_query", fake_query)
    found = photos.city_photos(["Atina, Yunanistan", "Mercury", "Oslo", " "])
    assert list(found) == ["Atina, Yunanistan"]
    assert found["Atina, Yunanistan"]["url"] == "https://img/Athens.jpg"
    # The credit lookup failed, so the source page has to carry the attribution.
    assert found["Atina, Yunanistan"]["source"].endswith("File:Athens.jpg")


def test_article_intros_use_the_language_of_the_plan(monkeypatch):
    def fake_query(api, titles, **params):
        if "lllang" in params:
            assert "en.wikipedia" in api
            return {"redirects": [{"from": "Sensoji", "to": "Sensō-ji"}], "pages": [
                {"title": "Sensō-ji", "langlinks": [{"title": "Sensō-ji (Tokyo)"}]}, {"title": "Shibuya Crossing"}]}
        assert "tr.wikipedia" in api and titles == ["Sensō-ji (Tokyo)"]
        return {"pages": [{"title": "Sensō-ji (Tokyo)", "extract": "Sensō-ji (浅草寺) bir Budist tapınağıdır."}]}

    monkeypatch.setattr(photos, "_query", fake_query)
    found = photos.article_intros(["Sensoji", "Shibuya Crossing"], "tr")
    assert list(found) == ["Sensoji"]
    assert found["Sensoji"]["name"] == "Sensō-ji"
    assert found["Sensoji"]["text"] == "Sensō-ji bir Budist tapınağıdır."
    assert photos._intro("A tower (T; x (y)), is in Tokyo. It is behind M (678 m (2,227 ft) and B.") == "A tower is in Tokyo."


def test_trip_book_has_every_day_with_its_stops():
    with open(os.path.join(os.path.dirname(photos.__file__), "sample_trip.json"), encoding="utf-8") as file:
        sample = json.load(file)
    place = {"name": "Tokyo Skytree", "lat": 35.7, "lon": 139.8, "day": 1}
    trip = {"plan": sample["tr"]["plan"], "places": [place], "start_date": date(2027, 4, 14)}
    budgets = [read_budget(body) for _, body in split_sections(split_plan(trip["plan"]).extras)]
    photo = {"url": "https://x/a.jpg", "author": "Ada", "license": "CC0", "source": "https://x"}
    book = book_pages(trip, "tr", {"Tokyo Skytree": photo}, {}, None, budgets)
    first, second = book["days"][:2]
    assert len(book["days"]) == 5 and "14 Nisan" in first["when"] and "15 Nisan" in second["when"]
    assert [slot["name"] for slot in first["slots"]] == ["Sabah", "Öğleden sonra", "Akşam"]
    assert first["stops"][0]["name"] == "Tokyo Skytree" and first["photo"]["credit"] == "Ada, CC0"
    assert second["stops"] == [] and second["photo"] is None
    assert book["tips"] and "**" not in json.dumps(book)


def test_share_links_only_open_the_trip_they_were_made_for(monkeypatch):
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "test-secret")
    token = share_token("trip-1")
    assert read_share_token(token) == "trip-1"
    assert read_share_token(token.replace("trip-1", "trip-2")) is None
    assert read_share_token("trip-1") is None
    assert read_share_token("trip-1.ş") is None
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "another-secret")
    assert read_share_token(token) is None


PLACES = [{"name": "Colosseum", "day": 1}, {"name": "Pantheon", "day": 2}, {"name": "Trevi Fountain", "day": 2}]


def test_each_browser_has_one_opinion_per_trip(fake_supabase):
    opinions.save_opinion("t1", "a", "  Ada   Lovelace ", {"Colosseum": True}, " Hi ")
    opinions.save_opinion("t1", "a", "Ada", {"Colosseum": False}, "")
    opinions.save_opinion("t1", "b", "Can", {}, "x" * 900)
    opinions.save_opinion("t2", "a", "Ada", {}, "Other trip")
    rows = {row["visitor"]: row for row in opinions.get_opinions("t1")}
    assert set(rows) == {"a", "b"}
    assert rows["a"]["votes"] == {"Colosseum": False} and len(rows["b"]["comment"]) == opinions.MAX_COMMENT
    opinions.delete_opinion("t1", "a")
    assert [row["visitor"] for row in opinions.get_opinions("t1")] == ["b"]
    assert len(opinions.get_opinions("t2")) == 1


def test_a_shared_plan_takes_a_limited_number_of_opinions(fake_supabase):
    for number in range(opinions.MAX_PER_TRIP):
        opinions.save_opinion("t1", str(number), "A", {}, "Hi")
    opinions.save_opinion("t1", "0", "A", {}, "Changed")  # an earlier visitor can still change theirs
    with pytest.raises(opinions.TooManyOpinions):
        opinions.save_opinion("t1", "new", "A", {}, "Hi")


def test_opinions_changed_during_the_update_stay_waiting(fake_supabase):
    opinions.save_opinion("t1", "a", "Ada", {}, "Museums")
    opinions.save_opinion("t1", "b", "Can", {}, "Food")
    read = [dict(row) for row in opinions.get_opinions("t1")]
    assert opinions.waiting_counts(["t1", "t2"]) == {"t1": 2}
    for row in fake_supabase._tables[opinions.TABLE]:
        if row["visitor"] == "b":
            row["updated_at"] = "2030-01-01T00:00:00+00:00"
    opinions.mark_applied(read)
    assert opinions.waiting_counts(["t1", "t2"]) == {"t1": 1}
    assert opinions.waiting_counts([]) == {}


def test_change_request_counts_the_votes():
    rows = [
        {"author": "Ada", "votes": {"Colosseum": True, "Pantheon": False, "Gone": False}, "comment": 'Less "walking"\nplease',
         "applied": False},
        {"author": "Can", "votes": {"Colosseum": False, "Pantheon": False}, "comment": "", "applied": True},
    ]
    assert opinions.tally(rows, PLACES) == [("Colosseum", ["Ada"], ["Can"]), ("Pantheon", [], ["Ada", "Can"])]
    keep, take_out = opinions.change_request(rows, PLACES).splitlines()[1:3]
    assert "Colosseum" in keep and "Pantheon" in take_out and "Gone" not in take_out
    assert opinions.change_request(rows, PLACES).splitlines()[-1] == '- "Ada": "Less \\"walking\\"\\nplease"'


def test_only_answers_that_ask_for_a_change_need_an_update():
    def answer(votes, comment="", applied=False):
        return {"author": "Ada", "votes": votes, "comment": comment, "applied": applied}

    assert not opinions.needs_update([], PLACES)
    assert not opinions.needs_update([answer({"Colosseum": True, opinions.DATES: False})], PLACES)
    assert opinions.needs_update([answer({"Colosseum": False})], PLACES)
    assert not opinions.needs_update([answer({"Colosseum": False}), answer({"Colosseum": True}, applied=True)], PLACES)
    assert opinions.needs_update([answer({}, "Less walking")], PLACES)
    assert not opinions.needs_update([answer({}, "Less walking", applied=True)], PLACES)
    assert "walking" not in opinions.change_request([answer({}, "Less walking", applied=True)], PLACES)
    assert opinions.date_votes([answer({opinions.DATES: False}), answer({})]) == ([], ["Ada"])


def test_a_trip_shared_without_an_account_moves_to_the_account(fake_supabase):
    guest = memory_store.GUEST + "a" * 32
    trip_id = _save(user_id=guest)
    assert memory_store.get_trip(trip_id, guest)["mine"]
    assert not memory_store.get_trip(trip_id, memory_store.GUEST + "b" * 32)["mine"]
    assert not memory_store.get_trip(trip_id)["mine"]
    assert memory_store.all_known_destinations() == []  # a guest's trip is not listed for everybody
    assert memory_store.claim_trips(memory_store.GUEST + "b" * 32, "ada@example.com") == 0
    assert memory_store.claim_trips(guest, "ada@example.com") == 1
    assert memory_store.recall_all_trips(guest) == []
    assert [trip["id"] for trip in memory_store.recall_all_trips("ada@example.com")] == [trip_id]
    assert memory_store.get_trip(trip_id, "ada@example.com")["mine"]


def test_get_trip_leaves_out_the_account(fake_supabase):
    trip_id = _save()
    trip = memory_store.get_trip(trip_id)
    assert trip["destination"] == "Lisbon, Portugal"
    assert "user_id" not in trip
    assert memory_store.get_trip("missing") is None


def test_plan_to_ics_has_one_event_per_day():
    plan = ("# Lizbon\n\n## Day 1: Alfama, kale\n- **Sabah:** Şato; *manzara*, uzun " + "ğ" * 80 + "\n- **Akşam:** Fado\n\n"
            "## Day 2: Belém\n- Kule\n\n## Budget\n| A | B |")
    ics = plan_to_ics(plan, "Lizbon", date(2027, 2, 28), "tr").decode()
    assert ics.count("BEGIN:VEVENT") == 2
    assert "DTSTART;VALUE=DATE:20270228" in ics and "DTSTART;VALUE=DATE:20270301" in ics
    assert "SUMMARY:Lizbon: Alfama\\, kale" in ics
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))
    assert "Şato\\; manzara\\, uzun" in ics.replace("\r\n ", "")


def test_city_suggestions_are_complete_in_both_languages():
    for language, rome, italy in (("tr", "Roma", "İtalya"), ("en", "Rome", "Italy")):
        data = city_suggestions(language)
        labels = [(city["name"], city["country"]) for city in data["cities"]]
        assert (rome, italy) in labels
        assert len(labels) == len(set(labels))
        assert all(all(city["also"]) and "=" not in city["value"] for city in data["cities"])
        assert all(len(group["cities"]) == 6 for group in data["groups"])
    values = {city["name"]: city["value"] for city in city_suggestions("tr")["cities"]}
    assert values["Santiago"] == "Santiago, Şili"  # several cities share this name
    assert values["Kapadokya"] == "Kapadokya"


def test_map_link_searches_one_place_and_routes_through_several():
    assert "/maps/search/" in map_link(["Colosseum"], "Rome")
    route = map_link(["Colosseum", "Pantheon", "Trevi Fountain"], "Rome")
    assert "origin=Colosseum%2C+Rome" in route and "waypoints=Pantheon%2C+Rome" in route


def test_fixed_words_are_given_in_the_language_of_the_plan():
    english, turkish = (agent._system_message(language, []).content for language in ("en", "tr"))
    assert "Transport, Accommodation" in english and "Ulaşım" not in english
    assert "Morning, Afternoon" in english and "Sabah" not in english
    assert "Ulaşım, Konaklama" in turkish and "Transport, Accommodation" not in turkish
    assert "Sabah, Öğleden sonra" in turkish and "Morning, Afternoon" not in turkish


def test_agent_refuses_places_that_do_not_exist(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test")

    async def fake_turn(*args, **kwargs):
        return {"messages": [AIMessage(content="UNKNOWN_DESTINATION")], "steps": []}

    monkeypatch.setattr(agent, "_run_agent_turn", fake_turn)
    with pytest.raises(agent.UnknownDestination):
        agent.generate_travel_plan("asdfqwer", 3, 600, [], "Balanced")


def test_plan_to_pdf_handles_turkish_tables_and_emoji():
    pdf = plan_to_pdf("# İstanbul 🧭\n\nŞiş, çay, ığdır\n\n| Kalem | Tutar |\n|---|---|\n| **Yemek** | 100 € |\n| Eksik |\n")
    assert pdf.startswith(b"%PDF")


def test_trip_length_and_links_agree_on_nights():
    start = date(2027, 4, 10)
    end = return_date(start, 5)
    assert (end - start).days == 4
    hotels = booking_hotels_link("Tokyo, Japan", start, end, travelers=3)
    assert "checkin=2027-04-10" in hotels and "checkout=2027-04-14" in hotels
    assert "group_adults=3" in hotels and "no_rooms=2" in hotels
    assert "3%20adults" in google_flights_link("Istanbul", "Tokyo", start, end, travelers=3)


def test_locate_places_drops_results_far_from_the_destination(monkeypatch):
    def fake_get(url, params=None, timeout=None, headers=None):
        if params.get("generator") == "search":
            return _FakeHttpResponse({})
        if url == mcp_server.WIKIPEDIA_API:
            return _FakeHttpResponse({"query": {
                "normalized": [{"from": "near museum", "to": "Near museum"}],
                "redirects": [{"from": "Near museum", "to": "Near Museum"}],
                "pages": [
                    {"title": "Near Museum", "coordinates": [{"lat": 10.01, "lon": 20.01}]},
                    {"title": "Far Museum", "coordinates": [{"lat": 50.0, "lon": 100.0}]},
                    {"title": "Nothing", "missing": True},
                ],
            }})
        return _fake_weather_get(url, params, timeout)

    monkeypatch.setattr(mcp_server.requests, "get", fake_get)
    monkeypatch.setattr(mcp_server, "_guide", lambda destination: {"listings": [], "text": "the old quarter nearby"})
    result = mcp_server.locate_places("Testville", ["near museum", "Far Museum", "Nothing"], [1, 1, 2])
    assert result["found"] == [{"day": 1, "name": "near museum", "lat": 10.01, "lon": 20.01}]
    assert result["not_found"] == ["Far Museum", "Nothing"]
    known = mcp_server.locate_places("Testville", ["Nothing", "Old Quarter"], [1, 2])
    assert (known["not_found"], known["exists_but_not_on_the_map"]) == (["Nothing"], ["Old Quarter"])
    assert "error" in mcp_server.locate_places("Testville", ["Near Museum"], [])


def _fake_turn(plan):
    async def run(thread_id, messages, on_event=None, fixed_args=None, days=None, **team):
        run.messages, run.fixed_args = messages, fixed_args
        return {"messages": [*messages, agent.AIMessage(content=plan)], "steps": []}
    return run


def test_refining_a_saved_trip_rebuilds_the_conversation_and_saves(fake_supabase, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    trip = {**fake_supabase.table("trips").insert({
        "user_id": "user-1", "destination": "Lisbon", "origin": "Istanbul", "days": 5, "budget": 600,
        "currency": "EUR", "interests": [], "travel_style": "Budget", "plan": "old plan",
    }).execute().data[0], "travelers": 2, "start_date": None}
    turn = _fake_turn(PLAN)
    monkeypatch.setattr(agent, "_run_agent_turn", turn)

    result = agent.refine_travel_plan("new-thread", "Make it shorter", trip, user_id="user-1")

    assert result.saved is True
    assert [type(m).__name__ for m in turn.messages] == ["SystemMessage", "HumanMessage", "AIMessage", "HumanMessage"]
    row = memory_store.recall_all_trips("user-1")[0]
    assert (row["plan"], row["days"]) == (PLAN, 2)


def test_planning_without_an_account_stores_nothing(fake_supabase, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    turn = _fake_turn(PLAN)
    monkeypatch.setattr(agent, "_run_agent_turn", turn)
    result = agent.generate_travel_plan("Lisbon", 2, 600, [], "Budget", origin="Istanbul", travelers=3)
    assert turn.fixed_args["calculate_travel_budget"] == {
        "days": 2, "travelers": 3, "total_budget": 600, "budget_currency": "EUR",
    }
    assert (result.plan, result.saved) == (PLAN, False)
    assert fake_supabase.table("trips").select("*").execute().data == []


def test_budget_uses_the_days_from_the_form_not_from_the_model():
    call = {"name": "calculate_travel_budget", "id": "1", "args": {"days": 3, "travelers": 4, "room_per_night": 2500}}
    used = []

    class FakeLLM:
        replies = [AIMessage(content="", tool_calls=[call]), AIMessage(content="plan")]

        async def ainvoke(self, messages):
            return self.replies.pop(0)

    async def call_tool(name, args):
        used.append(args)
        return CallToolResult(content=[TextContent(type="text", text="{}")])

    graph = agent._build_graph(FakeLLM(), call_tool).compile()
    asyncio.run(graph.ainvoke({"messages": [("user", "4 days")], "steps": [], "fixed_args": {"calculate_travel_budget": {"days": 4}}}))
    assert used == [{"days": 4, "travelers": 4, "room_per_night": 2500}]


GUIDE = """Intro.
== Get in ==
By plane.
== Eat ==
=== Budget ===
Trattoria Uno, Via Roma 1. Cheap pasta.
=== Splurge ===
Ristorante Due. Expensive.
== Drink ==
Bar Tre. Wine.
"""


def test_sights_of_one_day_that_are_far_apart_are_reported(monkeypatch):
    spots = {"Termessos": (36.98, 30.46), "Köprülü Canyon": (37.19, 31.18), "Hadrian's Gate": (36.885, 30.708)}
    monkeypatch.setattr(mcp_server, "_geocode", lambda name: {"latitude": 36.9, "longitude": 30.7, "feature_code": "PPL"})
    monkeypatch.setattr(mcp_server, "_wikipedia_coordinates", lambda titles: {name: spots[name] for name in titles})
    result = mcp_server.locate_places("Antalya", list(spots), [3, 3, 1])
    assert result["too_far_apart"] == ["Day 3: Termessos and Köprülü Canyon are 68 km apart"]
    assert "too_far_apart" not in mcp_server.locate_places("Antalya", list(spots), [2, 3, 1])


def test_guide_passages_carry_their_headings_and_skip_travel_to_the_city():
    assert travel_guide.split_passages("Rome", GUIDE) == [
        "Rome > Eat > Budget\nTrattoria Uno, Via Roma 1. Cheap pasta.",
        "Rome > Eat > Splurge\nRistorante Due. Expensive.",
        "Rome > Drink\nBar Tre. Wine.",
    ]


def test_guide_search_finds_the_closest_passages_and_stories_and_embeds_a_guide_once(monkeypatch, tmp_path):
    embedded = []

    def fake_embed(texts):
        embedded.append(len(texts))
        return [[text.lower().count("cheap") + 0.01, text.lower().count("wine") + 0.01] for text in texts]

    monkeypatch.setattr(travel_guide, "CACHE_DIR", tmp_path / "guides")
    monkeypatch.setattr(travel_guide, "PASSAGES_PER_QUERY", 1)
    monkeypatch.setattr(travel_guide, "embed", fake_embed)
    monkeypatch.setattr(travel_guide.requests, "get", lambda *a, **k: _FakeHttpResponse(
        {"query": {"pages": [{"title": "Rome", "extract": GUIDE}]}}))
    found = mcp_server.search_travel_guide("Rome, Italy", ["cheap food"])
    assert found["passages"] == ["Rome > Eat > Budget\nTrattoria Uno, Via Roma 1. Cheap pasta."]
    assert found["url"] == "https://en.wikivoyage.org/wiki/Rome"
    found = mcp_server.search_travel_guide("Rome", ["wine"], ["Wine wine at Bar Quattro, not cheap"])
    assert "Bar Tre" in found["passages"][0]
    assert found["traveler_stories"] == ["Wine wine at Bar Quattro, not cheap"]
    assert embedded == [3, 1, 2]


def test_guide_search_reports_a_missing_guide(monkeypatch, tmp_path):
    monkeypatch.setattr(travel_guide, "CACHE_DIR", tmp_path / "guides")
    monkeypatch.setattr(travel_guide.requests, "get", lambda *a, **k: _FakeHttpResponse(
        {"query": {"pages": [{"title": "Xyz", "missing": True}]}}))
    assert "error" in mcp_server.search_travel_guide("Xyz", ["food"])


def test_the_guide_is_credited_once_also_after_a_change():
    message = ToolMessage(content=json.dumps({"guide": "Rome", "url": "https://x/Rome"}), tool_call_id="1",
                          name="search_travel_guide")
    plan = agent._with_source(PLAN, [message], "tr")
    assert plan.endswith("## Kaynaklar\n- [Wikivoyage: Rome](https://x/Rome) (CC BY-SA 4.0)")
    assert agent._with_source(plan, [], "tr", plan) == plan
    assert agent._with_source(PLAN, [], "tr", plan).count("Kaynaklar") == 1
    assert "Kaynaklar" not in agent._with_source(PLAN, [], "tr")


def test_guide_search_falls_back_to_words_and_does_not_keep_a_guide_without_vectors(monkeypatch, tmp_path):
    def no_quota(texts):
        raise requests.HTTPError("429")

    monkeypatch.setattr(travel_guide, "CACHE_DIR", tmp_path / "guides")
    monkeypatch.setattr(travel_guide, "PASSAGES_PER_QUERY", 1)
    monkeypatch.setattr(travel_guide, "embed", no_quota)
    monkeypatch.setattr(travel_guide.requests, "get", lambda *a, **k: _FakeHttpResponse(
        {"query": {"pages": [{"title": "Rome", "extract": GUIDE}]}}))
    assert "Trattoria Uno" in mcp_server.search_travel_guide("Rome", ["cheap pasta"])["passages"][0]
    assert not (tmp_path / "guides").exists()


def test_a_long_guide_is_joined_into_few_enough_passages(monkeypatch):
    monkeypatch.setattr(travel_guide, "MAX_PASSAGES", 2)
    passages = travel_guide.split_passages("Rome", GUIDE)
    assert len(passages) == 2 and "Bar Tre" in passages[1]


def _ticket_api(monkeypatch, tickets):
    asked = []

    def get(url, params, **kwargs):
        if url == ticket_prices.CITY_API:
            return _FakeHttpResponse([{"code": {"Istanbul": "IST", "Rome": "ROM"}[params["term"]]}])
        asked.append(params["departure_at"])
        return _FakeHttpResponse({"currency": "eur", "data": tickets(params["departure_at"])})

    monkeypatch.setenv("TRAVELPAYOUTS_TOKEN", "test")
    monkeypatch.delenv("TRAVELPAYOUTS_MARKER", raising=False)
    monkeypatch.setattr(ticket_prices.requests, "get", get)
    return asked


TRIP_DATES = (datetime.date(2027, 4, 16), datetime.date(2027, 4, 18))


def test_ticket_price_falls_back_to_the_same_month(monkeypatch):
    found = {"price": 143.6, "link": "/search/x?t=1", "departure_at": "2027-04-09T08:00:00+03:00",
             "return_at": "2027-04-12T08:00:00+03:00"}
    asked = _ticket_api(monkeypatch, lambda when: [found] if when == "2027-04" else [])
    ticket = ticket_prices.cheapest_return("Istanbul", "Rome, Italy", *TRIP_DATES, "EUR")
    assert asked == ["2027-04-16", "2027-04"]
    assert ticket == {"price": 144, "currency": "EUR", "url": "https://www.aviasales.com/search/x?t=1",
                      "depart": "2027-04-09", "return": "2027-04-12"}


def test_no_ticket_price_without_a_token_or_a_flight(monkeypatch):
    _ticket_api(monkeypatch, lambda when: [])
    assert ticket_prices.cheapest_return("Istanbul", "Rome", *TRIP_DATES, "EUR") is None
    assert ticket_prices.cheapest_return("Rome", "Rome", *TRIP_DATES, "EUR") is None
    monkeypatch.delenv("TRAVELPAYOUTS_TOKEN")
    assert ticket_prices.cheapest_return("Istanbul", "Rome", *TRIP_DATES, "EUR") is None


def test_the_ticket_is_only_credited_when_the_budget_used_it():
    ticket = {"price": 144, "currency": "EUR", "url": "https://x", "depart": "2027-04-09", "return": "2027-04-12"}
    used = lambda price: [AIMessage(content="", tool_calls=[{
        "name": "calculate_travel_budget", "args": {"return_ticket_per_person": price}, "id": "1"}])]
    assert "144 EUR" in agent._with_source(PLAN, used(144.0), "en", ticket=ticket)
    assert agent._with_source(PLAN, used(90), "en", ticket=ticket) == PLAN


def test_a_change_after_a_restart_continues_the_stored_conversation(monkeypatch):
    stored = [HumanMessage(content="old request"), AIMessage(content=PLAN)]
    monkeypatch.setattr(agent, "load_messages", lambda trip_id, user_id: stored if user_id == "u1" else [])
    trip = {"id": "t1"}
    assert agent._stored_conversation(trip, "u1") == stored
    assert agent._stored_conversation(trip, "") == []

    def no_table(*args):
        raise RuntimeError("relation does not exist")

    monkeypatch.setattr(agent, "load_messages", no_table)
    assert agent._stored_conversation(trip, "u1") == []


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


def test_looking_up_some_sights_again_keeps_the_others_on_the_map():
    def looked_up(found, not_found=(), **more):
        places = [{"day": day, "name": name} for name, day in found]
        return ToolMessage(json.dumps({"found": places, "not_found": list(not_found), **more}),
                           name="locate_places", tool_call_id="x")

    def names(*messages):
        return [place["name"] for place in agent._located_places(list(messages)) or []]

    first = looked_up([("Colosseum", 1), ("Trevi Fountain", 3)], ["Panteon"])
    assert names(first, looked_up([("Pantheon", 2)])) == ["Colosseum", "Pantheon", "Trevi Fountain"]
    assert names(first, looked_up([], ["Panteon"])) == ["Colosseum", "Trevi Fountain"]
    # The whole trip again replaces everything, a day that was too long only that day.
    assert names(first, looked_up([("Forum", 1), ("Vatican", 2), ("Navona", 3)])) == ["Forum", "Vatican", "Navona"]
    far = looked_up([("Colosseum", 1), ("Trevi Fountain", 3), ("Ostia", 3)], too_far_apart=["Day 3"])
    assert names(far, looked_up([("Trevi Fountain", 3), ("Navona", 3)])) == ["Colosseum", "Trevi Fountain", "Navona"]
    # A later request counts alone, and one without a look-up changes nothing.
    assert names(first, HumanMessage("change"), looked_up([("Vatican", 2)])) == ["Vatican"]
    assert names(first, HumanMessage("change")) == ["Colosseum", "Trevi Fountain"]
    assert agent._located_places([HumanMessage("plan")]) is None


LISTINGS = """== See ==
* {{see
| name=City Museum | alt=Museo Civico | lat=10.0 | long=20.0
| hours=Tue-Sun 10:00-18:00 | price={{EUR|12}} | lastedit=2025-01-01
| content=Old [[Rome|Roman]] things.
}}
== Eat ==
* {{eat | name=Trattoria Uno | lat=10.001 | long=20.0 | hours=Closed Mondays | content=Fresh pasta. | lastedit=2025-02-02}}
* {{eat | name=Osteria Due | lat=10.004 | long=20.0 | content=Fish. {{dead link|date=2020}} | lastedit=2024-02-02}}
* {{listing | type=eat | name=Old Place | lat=10.0 | long=20.0 | content=Soup.}}
* {{eat | name=Far Away | lat=11 | long=20.0 | content=Steak. | lastedit=2025-02-02}}
"""


def test_venues_near_the_sights_are_open_on_that_weekday():
    listings = venues.read_listings("Testville", LISTINGS)
    museum = listings[0]
    assert (museum["price"], museum["about"], museum["also"]) == ("12", "Old Roman things.", ["Museo Civico"])
    sights = [{"day": 1, "name": "Museo Civico", "lat": 10.0, "lon": 20.0}]

    def offered(start):
        day = venues.for_days(listings, sights, start)[0]
        return [place["name"] for place in day["places_to_eat"]], [sight["closed"] for sight in day["opening_hours"]]

    assert offered(date(2027, 1, 25)) == (["Osteria Due", "Old Place"], [True])  # a Monday
    assert offered(date(2027, 1, 26)) == (["Trattoria Uno", "Osteria Due", "Old Place"], [False])
    assert offered(None) == (["Trattoria Uno", "Osteria Due", "Old Place"], [False])


@pytest.mark.parametrize("hours, closed", [
    ("Tue-Sun 10:00-12:30, 13:00-17:00", {0}),
    ("Lunch and dinner. Closed Mondays", {0}),
    ("Thu-Mon 10:00-13:00 and 15:00-18:00, Tue Wed closed", {1, 2}),
    ("Mon-Fri 10:00-16:30; closed Sat Sun & holidays", {5, 6}),
    ("Sun - Thu 9-18, Fri 9-14", {5}),
    ("Tue-Sun 09:30-17:00 year round; Mar-Dec: Fri to 20:00; Mar-Aug: Sat Sun to 18:00", {0}),
    ("M-F 11:15-15:00 (lunch), 17:30-21:00 (dinner)", {5, 6}),
    ("Mon-Sat 09:00-17:00, Sun 09:00-13:00 (last entrance 30 min before closing)", set()),
    # Not clear enough to say that somebody would stand in front of a closed door:
    ("09:00 until one hour before sunset, and 09:00 to 14:00 on Mondays", set()),
    ("08:00-12:00, 15:30-19:00, closed Thu afternoon", set()),
    ("12:00-14:00, closed the third Tue of each month", set()),
    ("Feb-Dec: Wed-Mon 09:00-12:00", set()),
    ("by appointment only", set()),
    ("", set()),
])
def test_opening_hours_as_people_write_them(hours, closed):
    assert {day for day in range(7) if venues.is_closed(hours, day)} == closed


GOOD_PLAN = """# Trip

Overview.

## Day 1: Museum
- **Sabah:** Müze.
- **Öğleden sonra:** Yürüyüş.
- **Akşam:** Trattoria Uno'da makarna.

## Bütçe
| Kategori | Tutar |
|---|---|
| Ulaşım | 300 EUR |
| Yeme-İçme | 1.200 EUR |
| **Toplam** | **1.500 EUR** |
| **Kalan** | **-100 EUR** |
"""


def _tool(name, result):
    return ToolMessage(json.dumps(result), name=name, tool_call_id="x")


def _facts(closed=False, not_found=()):
    return [
        HumanMessage("Plan it"),
        _tool("calculate_travel_budget", {"currency": "EUR", "breakdown": {"transport": 300, "food": 1200},
                                          "estimated_total": 1500, "remaining_budget": -100}),
        _tool("locate_places", {"found": [{"day": 1, "name": "City Museum"}], "not_found": list(not_found)}),
        _tool("find_venues", {"days": [{
            "day": 1, "weekday": "Monday",
            "opening_hours": [{"name": "City Museum", "hours": "Tue-Sun", "closed": closed}],
            "places_to_eat": [{"name": "Restaurant Trattoria Uno", "near": "City Museum", "walk_minutes": 2, "page": "Testville/Centre"}],
        }]}),
    ]


def test_plan_check_finds_what_is_wrong():
    assert find_problems(GOOD_PLAN, _facts(), 1) == []

    def one(plan=GOOD_PLAN, messages=None, days=1):
        problems = find_problems(plan, messages or _facts(), days)
        assert len(problems) == 1, problems
        return problems[0]

    assert "Day 1 names no real place to eat" in one(GOOD_PLAN.replace("Trattoria Uno'da makarna", "yerel bir restoranda yemek"))
    assert "budget table does not match" in one(GOOD_PLAN.replace("1.500", "1.400"))
    assert "two-column table" in one(GOOD_PLAN.split("## Bütçe")[0])
    assert "exactly three bullets" in one(GOOD_PLAN.replace("- **Öğleden sonra:** Yürüyüş.\n", ""))
    assert "each of the 2 days" in one(days=2)
    assert "City Museum is closed then" in one(messages=_facts(closed=True))
    assert "No source knows Beer Museum" in one(messages=_facts(not_found=["Beer Museum"]))
    # A place from the guide's part about food will do as well, a sight or another part of it won't.
    guide = _tool("search_travel_guide", {"passages": ["X > Eat\nCasa Tre, fish.", "X > See\nBig Tower and City Museum"]})
    for name, count in (("Casa Tre", 0), ("Big Tower", 1), ("City Museum", 1)):
        assert len(find_problems(GOOD_PLAN.replace("Trattoria Uno", f"**{name}**"), [*_facts(), guide], 1)) == count
    # A change asked for by the traveler may leave the restaurants out, and an older request's look-ups don't count.
    assert find_problems(GOOD_PLAN.replace("Trattoria Uno'da makarna", "Serbest"), _facts()) == []
    assert find_problems(GOOD_PLAN, [*_facts(closed=True, not_found=["X"]), HumanMessage("change")]) == []
    assert find_problems("UNKNOWN_DESTINATION", [], 3) == []


def _checked_run(replies, problems_of):
    seen, events = [], []

    class FakeLLM:
        async def ainvoke(self, messages):
            seen.append(messages)
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return AIMessage(content=reply)

    graph = agent._build_graph(FakeLLM(), None, lambda kind, detail: events.append(detail),
                               lambda plan, messages: problems_of[plan]).compile()
    state = asyncio.run(graph.ainvoke({"messages": [HumanMessage("plan")], "steps": [], "fixed_args": {}, "draft": None}))
    return agent._final_plan(state), len(seen), events, state


def test_a_plan_with_problems_is_corrected_once(monkeypatch):
    found = {"good": [], "bad": ["no lunch"], "still bad": ["no dinner"], "worse": ["no lunch", "no days"]}
    assert _checked_run(["good"], found)[:2] == ("good", 1)
    plan, calls, events, state = _checked_run(["bad", "good"], found)
    assert (plan, calls) == ("good", 2)
    assert [event for event in events if event] == ["check", "fix", "check"]
    assert "no lunch" in state["messages"][2].content
    assert _checked_run(["bad", "still bad"], found)[:2] == ("still bad", 2)
    assert _checked_run(["bad", "worse"], found)[:2] == ("bad", 2)
    # Out of quota during the correction: the traveler still gets the first plan.
    monkeypatch.setattr(agent, "MAX_LLM_ATTEMPTS", 1)
    assert _checked_run(["bad", RuntimeError("429")], found)[0] == "bad"


def test_the_check_does_not_start_a_new_request_for_the_map():
    first = _tool("locate_places", {"found": [{"day": 1, "name": "A"}, {"day": 2, "name": "B"}], "not_found": ["C"]})
    again = _tool("locate_places", {"found": [{"day": 2, "name": "D"}], "not_found": []})
    places = agent._located_places([HumanMessage("plan"), first, HumanMessage("problems", name=agent.CHECK), again])
    assert [place["name"] for place in places] == ["A", "B", "D"]


def test_pages_of_the_places_to_eat_are_credited():
    plan = agent._with_source(GOOD_PLAN, _facts(), "tr")
    assert plan.endswith("- [Wikivoyage: Testville/Centre](https://en.wikivoyage.org/wiki/Testville/Centre) (CC BY-SA 4.0)")


def test_a_wrong_title_is_only_replaced_by_one_with_all_its_words(monkeypatch):
    def fake_get(url, params=None, timeout=None, headers=None):
        return _FakeHttpResponse({"query": {"pages": [
            {"title": "Beer in Prague", "index": 1, "coordinates": [{"lat": 1, "lon": 1}]},
            {"title": "Prague astronomical clock", "index": 2, "coordinates": [{"lat": 50.1, "lon": 14.4}]},
        ]}})

    monkeypatch.setattr(mcp_server.requests, "get", fake_get)
    assert mcp_server._search_wikipedia("Astronomical Clock", "Prague") == ("Prague astronomical clock", (50.1, 14.4))
    assert mcp_server._search_wikipedia("Prague Beer Museum", "Prague") is None


@pytest.mark.parametrize("request_, days", [
    ("2. günü daha sakin yap", {2}), ("İkinci günü daha sakin yap", {2}), ("2 ve 3. günleri değiştir", {2, 3}),
    ("2. ve 4. gün daha az yürüyelim", {2, 4}), ("2'nci güne müze ekle", {2}), ("son günü boş bırak", {5}), ("ilk gün geç kalkalım", {1}),
    ("Make day 2 more relaxed", {2}), ("days 2-4 with fewer museums", {2, 3, 4}), ("the second and last day", {2, 5}), ("more food on the 3rd day", {3}),
    ("2. günü sakinleştir, diğer günler aynı kalsın", {2}), ("Diğer günlere dokunmadan 3. güne müze ekle", {3}),
    ("Keep the other days the same, but make day 2 calmer", {2}), ("Don't change the other days, make day 4 calmer", {4}),
    # may concern the whole trip, so nothing is held back
    ("daha ucuz yap", set()), ("otel hariç 100 € azalt", set()), ("3 güne indir", set()), ("make it 3 days", set()), ("add 2 days", set()),
    ("2. gün hariç her şeyi değiştir", set()), ("2. güne dokunma, daha çok müze olsun", set()), ("change everything except day 2", set()),
    ("ilk iki günü sakin yap, 4. güne müze ekle", set()), ("2. günü sakinleştir ve diğer günleri de değiştir", set()),
    ("2. günü değiştir ve daha ucuz otel bul", set()), ("9. günü değiştir", set()), ("Notes\n- \"2. gün yorucu\"", set()),
])
def test_the_days_a_request_names(request_, days):
    assert named_days(request_, 5) == days


THREE_DAYS = "# Trip\nOld.\n\n## Day 1: A\n- old one\n\n## Day 2: B\n- old two\n\n## Day 3: C\n- old three\n\n## Budget\nold sums"


def test_the_days_nobody_asked_about_are_copied_from_the_old_plan():
    new = THREE_DAYS.replace("old", "new").replace("Old", "New").replace("Day 3: C", "Day 3: Changed")
    kept = keep_days(THREE_DAYS, new, {2})
    assert kept == THREE_DAYS.replace("Old", "New").replace("old two", "new two").replace("old sums", "new sums")
    assert keep_days(THREE_DAYS, new, {1, 2, 3}) == new
    assert keep_days(THREE_DAYS, new.split("## Day 3")[0], {2}) is None  # another number of days


def test_changing_one_day_leaves_the_others_and_their_sights_alone(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    new = THREE_DAYS.replace("old", "new")

    def sight(day, name):
        return {"day": day, "name": name, "lat": 1.0, "lon": 1.0}

    def change(found):
        lookup = ToolMessage(json.dumps({"found": found, "not_found": []}), name="locate_places", tool_call_id="1")

        async def turn(thread_id, messages, on_event=None, fixed_args=None, keep=None):
            class FakeLLM:
                async def ainvoke(self, messages):
                    return AIMessage(content=new)
            graph = agent._build_graph(FakeLLM(), None, keep=keep).compile()
            return await graph.ainvoke({"messages": [*messages, lookup], "steps": [], "fixed_args": {}, "draft": None})

        monkeypatch.setattr(agent, "_run_agent_turn", turn)
        trip = {"plan": THREE_DAYS, "places": [sight(1, "Tower"), sight(2, "Café"), sight(3, "Bridge")], "start_date": None,
                "origin": "Istanbul", "destination": "Rome", "days": 3, "travelers": 1, "budget": 600, "currency": "EUR",
                "interests": [], "travel_style": "Budget"}
        result = agent.refine_travel_plan("thread", "Make day 2 calmer", trip)
        return result, [(place["day"], place["name"]) for place in result.places]

    result, places = change([sight(1, "Other"), sight(2, "Park"), sight(3, "Bridge")])
    assert result.plan == THREE_DAYS.replace("old two", "new two").replace("old sums", "new sums")
    assert places == [(1, "Tower"), (2, "Park"), (3, "Bridge")]
    assert result.steps[-1]["data"]["changed_days"] == [2]
    # A sight that moves to day 2 leaves the day it came from.
    result, places = change([sight(1, "Other"), sight(2, "Bridge"), sight(3, "Park")])
    assert "old one" in result.plan and "new three" in result.plan and places == [(1, "Tower"), (2, "Bridge"), (3, "Park")]
