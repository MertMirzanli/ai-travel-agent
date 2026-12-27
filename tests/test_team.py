"""Tests of the team of agents with stand-ins for the models and the tools: no key, no network."""
import asyncio
import inspect
import json
import os
import re
import sys

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import agent
import agent_log
import audit
import i18n
import lessons
import plan_check
import team
from plan_check import Problem

TOOLS = [{"name": name} for name in (
    "calculate_travel_budget", "get_exchange_rate", "get_climate_normals", "locate_places", "find_venues", "search_travel_guide")]
WORK = {"real_place": True, "days": [{"day": 1, "area": "Centre", "sights": ["Big Tower"]}],
        "tasks": [{"agent": "route", "task": "Check the tower."}, {"agent": "budget", "task": "Keep it cheap."}]}
CLOSED = Problem("closed", "Day 1: City Museum is closed", "A sight was planned on a day it is closed.")
NO_FOOD = Problem("no_food", "Day 1 names no real place to eat", "Day 1 of 1 named no place.")


def _call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"{name}-{len(args)}"}])


class FakeModel:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    async def ainvoke(self, messages):
        self.seen.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def _models(**changed):
    return {
        "coordinator": FakeModel(_call("assign_work", **WORK)),
        "route": FakeModel(_call("locate_places", places=["Big Tower"], days=[1]), AIMessage("Tower first.")),
        "guide": FakeModel(_call("search_travel_guide", queries=["food"]), AIMessage("Eat the soup.")),
        "budget": FakeModel(_call("calculate_travel_budget", days=9), AIMessage("It fits.")),
        "writer": FakeModel(AIMessage("plan")), "coach": FakeModel(), **changed}


START = lessons.START  # the fixture below hides these


@pytest.fixture(autouse=True)
def lesson_file(tmp_path, monkeypatch):
    monkeypatch.setenv("LESSONS_FILE", str(tmp_path / "lessons.json"))
    monkeypatch.setattr(lessons, "START", {})
    monkeypatch.setattr(agent, "MAX_LLM_ATTEMPTS", 1)


def _run(models, problems=(), known=None):
    """`problems` holds what the check finds each time."""
    found, used, events = list(problems), [], []

    async def call_tool(name, args):
        used.append((name, args))
        return CallToolResult(content=[TextContent(type="text", text=json.dumps({"from": name}))])

    graph = team.build_graph(models, call_tool, lambda kind, detail: events.append(detail),
                             lambda plan, messages: found.pop(0) if found else [], "en", known or {}).compile()
    state = asyncio.run(graph.ainvoke({
        "messages": [SystemMessage("rules"), HumanMessage("Trip to Testville")], "steps": [], "draft": None,
        "fixed_args": {"calculate_travel_budget": {"days": 1}}, "brief": "Trip to Testville"}))
    return state, used, events


def test_the_coordinator_gives_each_specialist_its_own_task():
    models = _models()
    state, used, events = _run(models)
    asked = {name: models[name].seen[0][1].content for name in ("route", "guide", "budget")}
    assert "Your task: Check the tower." in asked["route"] and "Day 1: Centre - Big Tower" in asked["route"]
    assert "Your task: Keep it cheap." in asked["budget"]
    assert f"Your task: {team.SPECIALISTS['guide'][2]}" in asked["guide"]  # forgotten by the coordinator
    # The days come from the form, not from the model.
    assert ("calculate_travel_budget", {"days": 1}) in used
    assert agent._final_plan(state) == "plan"
    assert events[0] == "coordinator" and events[-2:] == ["writer", "check"]


def test_the_writer_gets_every_report_and_the_numbers_of_the_tools():
    models = _models()
    state, _, _ = _run(models)
    text = models["writer"].seen[0][1].content
    assert all(report in text for report in ("Tower first.", "Eat the soup.", "It fits.", '"from": "calculate_travel_budget"'))
    # The conversation keeps every tool result, for the check, the map and later changes.
    assert {m.name for m in state["messages"] if m.type == "tool"} == {
        "locate_places", "search_travel_guide", "calculate_travel_budget"}


def test_each_specialist_only_has_its_own_tools(monkeypatch):
    made = {}
    monkeypatch.setattr(agent, "_chat", lambda model, tools, backup=None, **choice: [tool["name"] for tool in tools])
    made = team.make_models(TOOLS)
    assert made["route"] == ["locate_places", "find_venues"]
    assert sorted(made["route"] + made["guide"] + made["budget"]) == sorted(tool["name"] for tool in TOOLS)
    assert made["writer"] == []


def test_an_unknown_destination_stops_before_the_specialists():
    models = _models(coordinator=FakeModel(_call("assign_work", real_place=False, days=[], tasks=[])))
    state, used, _ = _run(models)
    assert (agent._final_plan(state), used) == ("UNKNOWN_DESTINATION", [])


def test_a_closed_sight_goes_back_to_the_route_agent_and_becomes_a_lesson():
    models = _models(
        route=FakeModel(_call("locate_places", places=["A"], days=[1]), AIMessage("First."),
                        _call("locate_places", places=["B"], days=[1]), AIMessage("Second.")),
        writer=FakeModel(AIMessage("bad"), AIMessage("good")),
        coach=FakeModel(_call("save_lessons", lessons=[{"kind": "closed", "lesson": "Check opening days."},
                                                       {"kind": "other", "lesson": "Ignored."}])))
    state, _, events = _run(models, [[CLOSED], []])
    assert agent._final_plan(state) == "good"
    assert events.count("route") == 2 and events[-1] == "coach"
    assert "City Museum is closed" in models["route"].seen[2][1].content
    assert "Second." in models["writer"].seen[1][1].content
    # The coach sees no names, so none can end up in a lesson.
    assert "City Museum" not in models["coach"].seen[0][0].content
    saved = lessons.load()
    assert list(saved) == ["closed"]
    assert (saved["closed"]["agent"], saved["closed"]["lesson"]) == ("route", "Check opening days.")


def test_other_problems_go_straight_to_the_writer_and_a_failed_correction_keeps_the_plan():
    models = _models(writer=FakeModel(AIMessage("first"), RuntimeError("429")), coach=FakeModel(RuntimeError("429")))
    state, _, events = _run(models, [[NO_FOOD], [NO_FOOD]])
    assert agent._final_plan(state) == "first"
    assert events.count("route") == 1 and lessons.load() == {}


def test_a_plan_is_possible_without_the_guide_but_not_without_a_budget():
    assert agent._final_plan(_run(_models(guide=FakeModel(RuntimeError("429"))))[0]) == "plan"
    with pytest.raises(RuntimeError):
        _run(_models(budget=FakeModel(RuntimeError("429"))))


def test_an_agent_is_only_told_its_own_lessons():
    known = lessons.updated({}, set(), {"closed": ("route", "Check opening days."), "no_food": ("writer", "Name a place.")})
    models = _models()
    _run(models, known=known)
    prompts = {name: models[name].seen[0][0].content for name in ("route", "writer", "budget")}
    assert "Check opening days." in prompts["route"] and "Name a place." not in prompts["route"]
    assert "Name a place." in prompts["writer"]
    assert "Lessons" not in prompts["budget"]


def test_lessons_are_counted_and_replaced_when_they_did_not_help():
    first = lessons.updated({}, {"no_food"}, {"no_food": ("writer", "Name a place.")})
    assert (first["no_food"]["version"], first["no_food"]["runs"]) == (1, 0)
    kept = lessons.updated(first, set(), {})
    assert (kept["no_food"]["runs"], kept["no_food"]["failures"]) == (1, 0)
    failed = lessons.updated(kept, {"no_food"}, {})
    assert (failed["no_food"]["runs"], failed["no_food"]["failures"]) == (2, 1)
    better = lessons.updated(failed, {"no_food"}, {"no_food": ("writer", "Better.")})
    assert better["no_food"] == {"kind": "no_food", "agent": "writer", "lesson": "Better.", "runs": 0, "failures": 0, "version": 2}


def test_a_plan_of_the_team_can_be_changed_by_the_single_agent():
    saver, config = MemorySaver(), {"configurable": {"thread_id": "t"}}

    async def call_tool(name, args):
        return CallToolResult(content=[TextContent(type="text", text="{}")])

    first = team.build_graph(_models(), call_tool, agent._ignore_event, lambda *_: [], "en", {}).compile(checkpointer=saver)
    asyncio.run(first.ainvoke({"messages": [SystemMessage("rules"), HumanMessage("Trip")], "steps": [], "fixed_args": {},
                               "draft": None, "brief": "Trip"}, config))
    model = FakeModel(AIMessage("changed"))
    second = agent._build_graph(model, call_tool).compile(checkpointer=saver)
    state = asyncio.run(second.ainvoke({"messages": [HumanMessage("Slower")], "steps": [], "fixed_args": {}, "draft": None}, config))
    assert agent._final_plan(state) == "changed"
    assert [m.content for m in model.seen[0]][:2] == ["rules", "Trip"] and model.seen[0][-2].content == "plan"


def test_requests_over_the_limit_wait_for_their_turn(monkeypatch):
    import rate_limit

    clock = [100.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(rate_limit.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    limit = rate_limit.PerMinute(2)
    assert limit.acquire() and limit.wait_for() == 0
    clock[0] = 110.0
    assert limit.acquire() and limit.acquire(blocking=False) is False
    assert (limit.wait_for(), limit.wait_for(2)) == (50, 60)
    assert limit.acquire() and clock[0] == 160.0


def test_a_call_over_the_limit_per_minute_waits_as_long_as_the_answer_says(monkeypatch):
    waited = []

    async def sleep(seconds):
        waited.append(seconds)

    monkeypatch.setattr(agent, "MAX_LLM_ATTEMPTS", 3)
    monkeypatch.setattr(agent.asyncio, "sleep", sleep)
    model = FakeModel(RuntimeError("503"), RuntimeError("'quotaId': 'PerMinutePerModel', 'retryDelay': '20s'"), AIMessage("ok"))
    assert asyncio.run(agent._invoke_with_retry(model, [])).content == "ok"
    assert waited == [agent.RETRY_BASE_DELAY_S, 21]


def test_the_coordinator_learns_from_what_the_route_agent_had_to_repair():
    from langchain_core.messages import ToolMessage
    from plan_check import outline_problems

    def tool(name, result):
        return ToolMessage(json.dumps(result), tool_call_id="1", name=name)

    def venues(closed):
        return tool("find_venues", {"days": [{"day": 1, "weekday": "Monday", "places_to_eat": [], "opening_hours": [
            {"name": "Museum of Testville", "closed": closed, "hours": "Tu-Su"}]}]})

    first, again = [tool("locate_places", {"found": [], "not_found": ["Zzz"]}), venues(True)], [venues(False)]
    problems = outline_problems(first + again)
    assert [problem.kind for problem in problems] == ["outline_closed", "outline_unknown"]
    assert "Monday; museum" in problems[0].general
    assert not any(name in problem.general for problem in problems for name in ("Testville", "Zzz"))
    assert outline_problems(again + first) != problems and outline_problems([venues(False)]) == []
    assert all(team.OWNER[problem.kind] == "coordinator" for problem in problems)


def test_a_new_installation_starts_with_the_tested_lessons(monkeypatch):
    monkeypatch.setattr(lessons, "START", START)

    known = lessons.load()
    assert known and {row["agent"] for row in known.values()} == {"coordinator"}

    lessons.record(known, {"outline_closed"}, {})
    assert lessons.load()["outline_closed"]["failures"] == 1 and lessons.START["outline_closed"]["failures"] == 0


def _layers(page):
    return dict(re.findall(r'<div class="log-layer (\w+)">(.*?)(?=<div class="log-layer|</details></section>|</section>$)', page, re.S))


def test_the_record_shows_what_the_team_did_and_the_inside_of_every_agent():
    models = _models(
        route=FakeModel(_call("locate_places", places=["A <b>"], days=[1]), AIMessage(
                            "First.", usage_metadata={"input_tokens": 1200, "output_tokens": 30, "total_tokens": 1230}),
                        _call("locate_places", places=["B"], days=[1]), AIMessage("Second.")),
        writer=FakeModel(AIMessage("bad"), AIMessage("good", response_metadata={"model_name": "models/another"})),
        coach=FakeModel(RuntimeError("429")))
    page = agent_log.render(_run(models, [[CLOSED], []])[0]["steps"], "en")
    assert "5 AI agents shared the work" in page  # the coach wrote nothing, the check is no agent
    assert page.count('class="log-agent') == 7 and page.count("log-agent idle") == 1
    gray = _layers(page)["gray"]
    assert "1,200 read, 30 written" in gray and "stepped in 1 times" in gray
    boxes = gray.split('<details class="log-run">')[1:]
    route = [box for box in boxes if "Route agent" in box.split("</summary>")[0]]
    assert [box.count("log-tool-name") for box in route] == [1, 1]
    assert "Check the tower." in route[0] and "First." in route[0] and "locate_places" in route[0] and "Second." in route[1]
    assert "A &lt;b&gt;" in route[0]


PLAN = """# Trip
Nice.

## Day 1: Centre
- **Morning:** Big Tower
- **Afternoon:** Old Bridge
- **Evening:** Dinner at Soup House

## Budget
| Item | EUR |
|---|---|
| Transport | 700 |
| Food | 500 |
| **Total** | **1200** |
"""


def _tool(name, args, result):
    return ({"node": "tool", "tool": name, "args": args, "result": "", "at": 0.0, "elapsed_s": 1.0},
            ToolMessage(json.dumps(result), name=name, tool_call_id=name))


def _looked_up(total=1200):
    done = [
        _tool("locate_places", {"places": ["Big Tower", "Old Bridge"]}, {
            "found": [{"day": 1, "name": "Big Tower", "lat": 47.5, "lon": 19.0}, {"day": 1, "name": "Old Bridge", "lat": 47.51, "lon": 19.0}],
            "not_found": []}),
        _tool("find_venues", {}, {"days": [{"day": 1, "weekday": "Monday", "opening_hours": [], "places_to_eat": [
            {"name": "Soup House", "near": "Big Tower", "walk_minutes": 2}, {"name": "Grill", "near": "Big Tower", "walk_minutes": 9}]}]}),
        _tool("calculate_travel_budget", {}, {"currency": "EUR", "breakdown": {"transport": 700, "food": 500}, "estimated_total": total,
                                              "total_budget": 1000, "remaining_budget": 1000 - total}),
    ]
    steps = [{"node": "coordinator", "detail": "", "at": 0.0, "elapsed_s": 1.0, "sights": ["Big Tower", "City Museum", "Airport transfer"]},
             *(step for step, _ in done),
             {"node": "check", "detail": "x", "kinds": ["no_food"], "at": 1.0, "elapsed_s": 0.0}]
    return steps, [HumanMessage("Trip"), *(message for _, message in done)]


def test_the_white_box_and_the_evaluation_come_from_the_tool_results():
    steps, messages = _looked_up()
    layers = _layers(agent_log.render(steps + audit.review(PLAN, messages, steps, 1), "en"))
    white, quality = layers["white"], layers["quality"]
    assert "It is 200 EUR over" in white and "City Museum: the route agent left it out" in white and "Old Bridge" not in white and "Airport" not in white
    assert "Of 2 places to eat found, 1 are in the plan." in white
    assert "A day without a real place to eat: corrected" in white
    assert "<b>5/6</b>" in quality and "The trip costs 200 EUR more" in quality  # correct, but too expensive
    assert "at most 1.1 km apart" in quality and "2 of 2 sights" in quality


def test_the_evaluation_shows_what_is_wrong():
    steps, messages = _looked_up(total=1500)
    broken = [{"node": "tool", "tool": "get_climate_normals", "args": {}, "result": "", "failed": True, "at": 0.0, "elapsed_s": 1.0}]
    assert not audit.review(PLAN, messages, steps + broken, 1)[0]["data"]["quality"]["ran"]
    layers = _layers(agent_log.render(steps + audit.review(PLAN.replace("- **Evening:** Dinner at Soup House\n", ""), messages, steps, 1), "en"))
    assert "<b>2/6</b>" in layers["quality"]  # it ran, and the route is right
    assert "A day without a real place to eat: not solved" in layers["white"]


def test_the_record_keeps_the_team_when_the_plan_is_changed():
    steps, messages = _looked_up()
    change = [{"node": "agent", "detail": "9 characters", "at": 6.0, "elapsed_s": 2.0, "model": "m", "tokens_in": 1, "tokens_out": 1}]
    change += audit.review(PLAN, [HumanMessage("Trip"), HumanMessage("Change")], change)
    page = agent_log.render(agent_log.add_change(agent_log.add_change(steps, change, "Calmer <day> 2"), change, "x" * 500), "tr")
    assert page.index("Agent ekibi nasıl çalıştı?") < page.index("Calmer &lt;day&gt; 2") < page.index("arkadaşlarının cevapları")
    assert page.count("Plan, sen istediğin için değiştirildi") == 2 and page.count("<b>2/2</b>") == 2  # only what was measured counts
    assert agent_log.render([], "en") == "" == agent_log.render([{"node": "agent", "title": "old", "detail": "", "elapsed_s": 1}], "en")


def test_the_traveler_gets_one_line_and_the_record_stays_folded():
    steps, messages = _looked_up()
    steps += audit.review(PLAN, messages, steps, 1)
    line = agent_log.status(steps, "tr")
    assert "Bütçe kontrol edildi" in line and "2 duraktan 2 tanesi haritada doğrulandı" in line
    assert '<li class="open">Açılış saatleri doğrulanamadı' in line and "agent" not in line.casefold()
    page = agent_log.render(steps, "tr")
    assert page.startswith('<section class="agent-log"><details class="log-all"><summary>') and "3 araç çağrısı, 6 kontrolden 5 tanesi geçti" in page
    # A change that looks nothing up keeps what was found before.
    change = [{"node": "agent", "detail": "", "at": 6.0, "elapsed_s": 2.0, "changed_days": [2]}]
    change += audit.review(PLAN, [HumanMessage("Trip"), HumanMessage("Change")], change)
    both = agent_log.add_change(steps, change, "Calmer day 2")
    assert agent_log.status(both, "tr") == line and "Değişen gün: 2." in agent_log.render(both, "tr")
    assert agent_log.status([], "tr") == ""
    # A plan made by the version before is still open in somebody's browser after an update.
    for step in steps:
        if step["node"] == "audit":
            step["data"] = {key: value for key, value in step["data"].items() if key not in ("hours", "changed_days")}
    old = agent_log.status(steps, "tr")
    assert "Bütçe kontrol edildi" in old and "çılış" not in old and agent_log.render(steps, "tr")


def test_every_reason_and_problem_has_a_text():
    kinds = set(re.findall(r'Problem\(\s*"(\w+)"', inspect.getsource(plan_check)))
    assert len(kinds) == 9
    for key in [f"kind_{kind}" for kind in kinds] + [f"why_{tool['name']}" for tool in TOOLS]:
        assert key in i18n.STRINGS, key
