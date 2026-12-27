"""Checks a finished plan with code, before the traveler sees it. What it finds goes back to
the agent, so every problem is written as an instruction."""
import json
import re

from langchain_core.messages import AnyMessage, HumanMessage, ToolMessage

from plan_view import _amount, day_slots, read_budget, split_plan, split_sections
from venues import plain

NO_PROBLEMS = "No problems found"
CHECK = "check"  # the name of the message with the problems, to tell it from what the traveler wrote


class Problem(str):
    """The text goes to the agent that corrects the plan. `kind` and `general` are for the coach
    in team.py: `general` holds no names, so nothing from a web page or a traveler gets into a lesson."""
    kind: str
    general: str

    def __new__(cls, kind: str, text: str, general: str = ""):
        problem = super().__new__(cls, text)
        problem.kind, problem.general = kind, general or text
        return problem


GENERIC = re.compile(r"\b(?:the|restaurant|restaurante|restaurace|ristorante|cafe|bar|pub|and|co)\b")


def _results(messages: list[AnyMessage], tool: str) -> list[dict]:
    found = []
    for message in messages:
        if isinstance(message, ToolMessage) and message.name == tool:
            try:
                result = json.loads(message.content)
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict) and "error" not in result:
                found.append(result)
    return found


def _this_turn(messages: list[AnyMessage]) -> list[AnyMessage]:
    starts = [i for i, message in enumerate(messages) if isinstance(message, HumanMessage) and message.name != CHECK]
    return messages[starts[-1]:] if starts else messages


def names(text: str, venue: str) -> bool:
    """Whether a text names this venue, also without the "Restaurant" of its full name."""
    whole = plain(venue)
    core = " ".join(GENERIC.sub(" ", whole).split())
    text = f" {plain(text)} "
    return f" {whole} " in text or (len(core) > 3 and f" {core} " in text)


def venues_named(plan: str, messages: list[AnyMessage]) -> list[dict]:
    """The places to eat from find_venues that the plan mentions."""
    offered = {place["name"]: place for result in _results(messages, "find_venues")
               for day in result.get("days", []) for place in day["places_to_eat"]}
    return [place for name, place in offered.items() if names(plan, name)]


def _budget_problems(extras: str, messages: list[AnyMessage]) -> list[str]:
    results = _results(messages, "calculate_travel_budget")
    if not results or "breakdown" not in results[-1]:
        return []
    result = results[-1]
    budget = next(filter(None, (read_budget(text) for _, text in split_sections(extras))), None)
    expected = ", ".join(f"{name} {amount}" for name, amount in result["breakdown"].items())
    whole = f"{expected}, total {result['estimated_total']}, remaining {result['remaining_budget']} {result['currency']}"
    if budget is None:
        return [Problem("budget_table", f"The budget table is missing or not a two-column table. It must hold: {whole}.",
                        "The budget table is missing or not a two-column table.")]
    total = _amount(budget.totals[0][1]) if budget.totals else None
    if total is None or abs(total - result["estimated_total"]) > 1 \
            or abs(sum(amount for _, _, amount in budget.items) - result["estimated_total"]) > 2:
        return [Problem("budget_table", f"The budget table does not match calculate_travel_budget. It must hold: {whole}.",
                        "The budget table does not hold the same amounts as calculate_travel_budget.")]
    return []


def find_problems(plan: str, messages: list[AnyMessage], days: int | None = None) -> list[str]:
    """`days` is the length asked for; without it (a change to a finished plan) the length and the
    places to eat are up to the traveler."""
    if "UNKNOWN_DESTINATION" in plan:
        return []
    parts, problems = split_plan(plan), []
    numbers = [number for number, _, _ in parts.days]
    if numbers != list(range(1, (days or len(numbers)) + 1)) or not numbers:
        problems.append(Problem("days", f"The plan must have one '## Day N: title' heading for each of the {days or 'its'} days, in order."))
    unfinished = [str(number) for number, _, body in parts.days if len(day_slots(body)) != 3]
    if unfinished:
        problems.append(Problem("bullets", f"Day {', '.join(unfinished)}: write exactly three bullets, for the morning, the afternoon and the evening."))
    problems += _budget_problems(parts.extras, messages)

    turn = _this_turn(messages)
    venues = _results(turn, "find_venues")
    if venues:
        eating = plain(" ".join(passage for result in _results(turn, "search_travel_guide") for passage in result["passages"]
                                if re.search(r"> (?:Eat|Drink)\b", passage)))
        sights = {plain(place["name"]) for result in _results(turn, "locate_places") for place in result["found"]}
        offered = [place["name"] for day in venues[-1]["days"] for place in day["places_to_eat"]]
        text = {number: f"{title} {body}" for number, title, body in parts.days}
        for day in venues[-1]["days"]:
            number = day["day"]
            for sight in day["opening_hours"]:
                if sight["closed"]:
                    problems.append(Problem(
                        "closed", f"Day {number} is a {day['weekday']} and {sight['name']} is closed then ({sight['hours']}). Move it to a "
                        "day when it is open or replace it, and call locate_places and find_venues again with the sights of every day."
                        + ("" if days else " If the traveler asked for it on this day, tell them in the overview in one sentence "
                                           "that it is closed then and what you did instead."),
                        f"A sight was planned on a {day['weekday']} although find_venues said it is closed then."))
            bold = [part for part in re.findall(r"\*\*(.+?)\*\*", text.get(number, "")) if len(plain(part)) > 3 and plain(part) not in sights]
            if days and number in text and day["places_to_eat"] and not any(names(text[number], name) for name in offered) \
                    and not any(plain(part) in eating for part in bold):
                near = "; ".join(f"{place['name']} ({place['walk_minutes']} min from {place['near']})" for place in day["places_to_eat"])
                problems.append(Problem("no_food", f"Day {number} names no real place to eat. Work one of these into it: {near}.",
                                        f"Day {number} of {days} named none of the {len(day['places_to_eat'])} places to eat found for it."))

    lookups = _results(turn, "locate_places")
    known = {name for result in lookups for name in (place["name"] for place in result["found"])}
    missing = [name for name in (lookups[-1]["not_found"] if lookups else []) if name not in known]
    if missing:
        problems.append(Problem(
            "unknown_place", f"No source knows {', '.join(missing)}. Write something else in its place, unless you only misspelled a sight that "
            "you are certain about. Do not look it up again.",
            f"{len(missing)} sights that locate_places could not find were left in the route."))
    return problems


SIGHT_WORDS = ("museum", "gallery", "palace", "castle", "church", "cathedral", "mosque", "synagogue", "market", "garden", "park")


def outline_problems(messages: list[AnyMessage]) -> list[Problem]:
    """What was wrong with the coordinator's outline: the route agent had to repair it. Only its
    first look-up counts, and `general` keeps no names, only which sort of sight it was."""
    problems = []
    places, venues = _results(messages, "locate_places")[:1], _results(messages, "find_venues")[:1]
    closed = [(day["weekday"], sight["name"]) for result in venues for day in result.get("days", [])
              for sight in day["opening_hours"] if sight["closed"]]
    if closed:
        sorts = sorted({word for _, name in closed for word in SIGHT_WORDS if word in name.lower()})
        days = ", ".join(sorted({weekday for weekday, _ in closed}))
        problems.append(Problem("outline_closed", f"Closed on their day: {', '.join(name for _, name in closed)}",
                                f"The outline put {len(closed)} sights on a day they are closed ({days}"
                                f"{'; ' + ', '.join(sorts) if sorts else ''}), so the route had to be changed and looked up again."))
    for result in places:
        if result.get("too_far_apart"):
            problems.append(Problem("outline_far", "Sights of one day are too far apart",
                                    "The outline put sights on the same day that are more than 40 km apart."))
        if result.get("not_found"):
            problems.append(Problem("outline_unknown", f"Not found: {', '.join(result['not_found'])}",
                                    f"{len(result['not_found'])} sights of the outline could not be found under the name given."))
    return problems


def as_message(problems: list[str]) -> HumanMessage:
    return HumanMessage(name=CHECK, content=(
        "An automatic check of this plan, not the traveler, found:\n" + "\n".join(f"- {problem}" for problem in problems)
        + "\n\nReply with the complete corrected plan in the same structure and language. Change only what these points need "
          "and copy everything else word for word. Do not mention the check."))
