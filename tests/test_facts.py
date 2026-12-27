"""Opening hours, routes and forecast (sight_facts.py), without a network."""
import datetime
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mcp_server
import sight_facts
import venues

TUESDAY, SUNDAY = datetime.date(2027, 1, 26), datetime.date(2027, 1, 31)
LOUVRE = "Mo,Th,Sa-Su 09:00-18:00; Tu off; We,Fr 09:00-21:00; Jan 01,May 01,Dec 25 off"
MONTHS = "Nov-Feb: Mo-Sa 09:00-18:00, Su 10:30-18:00; Mar-Oct: Mo-Fr 09:00-19:00, Su 10:30-19:00; PH off"


@pytest.mark.parametrize("text, date, hours", [
    (LOUVRE, TUESDAY, ""), (LOUVRE, SUNDAY, "09:00-18:00"), (LOUVRE, datetime.date(2027, 1, 1), ""), ("off", TUESDAY, ""),
    (MONTHS, SUNDAY, "10:30-18:00"), (MONTHS, datetime.date(2027, 7, 4), "10:30-19:00"), ("24/7", TUESDAY, "00:00-24:00"),
    ("Tu-Su 09:30-18:00; Th 09:30-21:45", datetime.date(2027, 1, 28), "09:30-21:45"), ("Sa-Th 10:00-17:00; Fr 10:00-20:30", TUESDAY, "10:00-17:00"),
    ("09:30-23:45; Jun 21-Sep 02: 09:00-00:45; Jul 14,Jul 15 off", TUESDAY, "09:30-23:45"),
    ("Jan 01-Mar 24,Oct 28-Dec 31: 08:30-18:15; Mar 25-Apr 29: 08:00-20:30", TUESDAY, "08:30-18:15"),
    ("Mo-Fr 09:00-12:00,14:00-18:00", TUESDAY, "09:00-12:00,14:00-18:00"),
    ('Mo-Su 09:00-22:00 open "Online tickets only"; 2028 Jan 26 off', TUESDAY, "09:00-22:00"),
    # not clear, so nothing is claimed
    ("sunrise-sunset", TUESDAY, None), ("Mo-Fr 08:00+", TUESDAY, None), ('"by appointment"', TUESDAY, None), ("easter off; Mo-Su 10:00-17:00", TUESDAY, None),
])
def test_the_hours_of_a_date(text, date, hours):
    assert sight_facts.hours_on(text, date) == hours


class _Answer:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


MUSEUM = {"day": 1, "name": "City Museum", "lat": 47.5, "lon": 19.0}


def _sources(monkeypatch, *entries):
    monkeypatch.setattr(sight_facts.requests, "get", lambda *a, **k: _Answer({"query": {
        "redirects": [{"from": "City Museum", "to": "Museum of the City"}],
        "pages": [{"title": "Museum of the City", "pageprops": {"wikibase_item": "Q1"}}]}}))
    monkeypatch.setattr(sight_facts.requests, "post", lambda *a, **k: _Answer({"elements": [
        {"center": {"lat": lat, "lon": 19.0}, "tags": {"wikidata": "Q1", **tags}} for lat, tags in entries]}))


def test_the_entry_with_hours_near_the_sight_is_taken(monkeypatch):
    _sources(monkeypatch, (47.5, {"name": "City Museum"}),
             (47.501, {"name": "City Museum", "opening_hours": LOUVRE, "fee": "yes", "website": "javascript:alert(1)", "check_date": "2026-09-23"}),
             (48.9, {"name": "City Museum", "opening_hours": "24/7"}))
    assert sight_facts.sight_facts([MUSEUM], {}) == {"City Museum": {"hours": LOUVRE, "website": "", "fee": "yes", "checked": "2026-09"}}


def test_a_street_is_always_open_but_a_market_is_not(monkeypatch):
    for tags, hours in (({"highway": "pedestrian"}, "24/7"), ({"type": "street"}, "24/7"), ({"highway": "pedestrian", "amenity": "marketplace"}, ""), ({"historic": "castle"}, "")):
        _sources(monkeypatch, (47.5, {"name": "City Museum", **tags}))
        assert sight_facts.sight_facts([MUSEUM], {})["City Museum"]["hours"] == hours


def test_a_long_walk_becomes_a_drive_and_days_are_not_joined(monkeypatch):
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        minutes = [10, 90, 5] if "routed-foot" in url else [3, 12, 2]
        return _Answer({"waypoints": [{"distance": 1}] * 4, "routes": [{"legs": [{"duration": m * 60, "distance": m * 80} for m in minutes]}]})

    monkeypatch.setattr(sight_facts.requests, "get", get)
    monkeypatch.setattr(sight_facts.time, "sleep", lambda seconds: None)
    ways = sight_facts.get_route_duration([{**MUSEUM, "day": day} for day in (1, 1, 1, 2)], {})
    assert [(i, way["by"], way["minutes"]) for i, way in ways.items()] == [(0, "foot", 10), (1, "car", 12)] and len(asked) == 2
    assert sight_facts.get_route_duration([{**MUSEUM, "day": day} for day in (1, 2)], {}) == {} and len(asked) == 2


def test_the_agents_see_a_sight_that_is_closed_on_its_date(monkeypatch):
    monkeypatch.setattr(venues, "load", lambda *a: {"listings": [], "text": ""})
    monkeypatch.setattr(mcp_server, "_geocode", lambda name: {"latitude": 47.5, "longitude": 19.0})
    monkeypatch.setattr(mcp_server, "_locate", lambda *a: {"City Museum": ("City Museum", (47.5, 19.0))})
    _sources(monkeypatch, (47.5, {"name": "City Museum", "opening_hours": LOUVRE}))
    result = mcp_server.find_venues("Testville", ["City Museum"], [1], TUESDAY.isoformat())
    assert result["days"][0]["opening_hours"] == [{"name": "City Museum", "hours": "closed on this date", "closed": True}] and "what_to_do" in result

    def offline(*args, **kwargs):
        raise requests.ConnectionError
    monkeypatch.setattr(sight_facts.requests, "get", offline)
    assert mcp_server.find_venues("Testville", ["City Museum"], [1], TUESDAY.isoformat())["days"][0]["opening_hours"] == []
