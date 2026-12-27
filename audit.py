"""Looks back at a finished plan for the record of the agents (agent_log.py): which decisions were
made and by which rule, and how good the plan is. Everything here comes from the tool results and
the checks of this very plan. No model is asked, so nothing is an explanation made up afterwards."""
import logging
import re
from difflib import SequenceMatcher

from langchain_core.messages import AnyMessage

from plan_check import _results, _this_turn, find_problems, outline_problems, venues_named
from plan_view import split_plan
from venues import distance_km, plain

logger = logging.getLogger(__name__)

# The kinds of problems (plan_check.py) that make each part of the evaluation fail
CHECKS = {"complete": {"days", "bullets"}, "budget": {"budget_table"}, "sources": {"unknown_place", "no_food"}, "route": {"closed", "far"}}

NO_SIGHT = re.compile(r"\b(?:airport|hotel|check-?in|check-?out|arrival|departure|transfer|flight)\b", re.I)  # the way there, not a choice


def _same(name: str, others: list[str]) -> bool:
    """Also under a slightly different spelling."""
    name = plain(name)
    return any(name in plain(other) or plain(other) in name or SequenceMatcher(None, name, plain(other)).ratio() > .6
               for other in others)


def _dropped(steps: list[dict], messages: list[AnyMessage]) -> list[dict]:
    """The sights that were suggested first and are not in the final route, with the reason if a tool gave one."""
    calls = [step["args"].get("places") or [] for step in steps if step.get("tool") == "locate_places"]
    lookups, venues = _results(messages, "locate_places"), _results(messages, "find_venues")
    if not lookups or not calls:
        return []
    kept = [place["name"] for place in lookups[-1]["found"]]
    first = next((step["sights"] for step in steps if step.get("sights")), []) or calls[0]
    unknown = [name for result in lookups for name in result.get("not_found", [])]
    closed = [sight["name"] for result in venues for day in result.get("days", []) for sight in day["opening_hours"] if sight["closed"]]
    # Known to Wikipedia but without a place on the map: still in the plan.
    unplaced = [name for result in lookups for name in result.get("exists_but_not_on_the_map", [])]
    return [{"name": name, "why": "closed" if _same(name, closed) else "unknown" if name in unknown else "other"}
            for name in dict.fromkeys(first) if not NO_SIGHT.search(name) and not _same(name, kept + unplaced)]


def _longest(found: list[dict]) -> float | None:
    """Kilometres between the two sights of one day that are furthest apart."""
    return max((distance_km(a["lat"], a["lon"], b["lat"], b["lon"])
                for i, a in enumerate(found) for b in found[i + 1:] if a["day"] == b["day"]), default=None)


def _review(plan: str, messages: list[AnyMessage], steps: list[dict], days: int | None) -> dict:
    turn = _this_turn(messages)
    kinds = {problem.kind for problem in find_problems(plan, messages, days)}
    lookups, venues, budgets = (_results(turn, tool) for tool in ("locate_places", "find_venues", "calculate_travel_budget"))
    if lookups and lookups[-1].get("too_far_apart"):
        kinds.add("far")
    # What a change did not look up again was not measured for it.
    measured = {"complete": True, "budget": bool(budgets), "route": bool(lookups), "sources": bool(lookups or venues)}
    checks = [step for step in steps if step["node"] == "check"]
    # A tool may fail once if the agent then got an answer from it.
    worked = {step["tool"] for step in steps if step["node"] == "tool" and not step.get("failed")}
    broken = sorted({step["tool"] for step in steps if step["node"] == "tool"} - worked)
    return {
        "tools": list(dict.fromkeys(step["tool"] for step in steps if step["node"] == "tool")),
        "budget": {key: budgets[-1][key] for key in ("currency", "estimated_total", "total_budget", "remaining_budget")} if budgets else None,
        "dropped": _dropped(steps, turn),
        "eat_offered": len({place["name"] for result in venues for day in result.get("days", []) for place in day["places_to_eat"]}),
        "eat_used": len(venues_named(plan, turn)),
        "failed": list(dict.fromkeys([problem.kind for problem in outline_problems(turn)] if days else []))
        + list(dict.fromkeys(kind for step in checks for kind in step.get("kinds", []))),
        "open": sorted(kinds),
        "days": len(split_plan(plan).days),
        "found": len(lookups[-1]["found"]) if lookups else 0,
        "asked": sum(len(lookups[-1].get(key, [])) for key in ("found", "not_found", "exists_but_not_on_the_map")) if lookups else 0,
        "hours": len({sight["name"] for day in venues[-1].get("days", []) for sight in day["opening_hours"]}) if venues else 0,
        "changed_days": next((step["changed_days"] for step in reversed(steps) if step.get("changed_days")), None),
        "longest_km": _longest(lookups[-1]["found"]) if lookups else None,
        "broken": broken,
        "quality": {"ran": not broken, **{name: not (kinds & wrong) for name, wrong in CHECKS.items() if measured[name]},
                    **({"affordable": budgets[-1]["remaining_budget"] >= 0} if budgets else {})},
    }


def review(plan: str, messages: list[AnyMessage], steps: list[dict], days: int | None = None) -> list[dict]:
    """One more step for the record. `days` as in find_problems."""
    try:
        return [{"node": "audit", "data": _review(plan, messages, steps, days)}]
    except Exception:  # noqa: BLE001 - the plan is finished and does not depend on its record
        logger.exception("Could not review the plan")
        return []
