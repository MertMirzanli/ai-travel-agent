import asyncio
import datetime
import json
import logging
import os
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from memory_store import recall_recent_trips, remember_trip, update_trip_plan
from plan_view import return_date, split_plan

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

SYSTEM_PROMPT = """You are an AI Travel Planning Agent. Create realistic, helpful,
personalized travel plans. Your answer must include a day-by-day itinerary,
recommended activities and food, practical travel tips, and an estimated budget.
Clearly state that all prices are estimates, not live or verified.

If the destination is not a real place (random letters, or a word that names no
place even allowing for typos), call no tools and answer with exactly
UNKNOWN_DESTINATION and nothing else. Never plan a trip to some other place.

You MUST call calculate_travel_budget once and present its actual result in the
budget table. Work out honest prices for this route and season before you look
at the budget. As a guide, a return economy ticket costs per person about
100-250 EUR for flights up to 3 hours, 250-500 EUR for 4 to 6 hours and
600-1200 EUR for long-haul, more in peak season; a bus or train is fine on short
routes. A simple double room is rarely under 40 EUR a night, and in expensive
cities rarely under 100. Then pick hotels, food and activities that suit the
travel style and, where possible, the budget. A budget that is too small must
show up as an overrun, never as a price nobody can book. Leave money over when
the trip costs less than the budget. Every price you pass and every amount in
the table is in the user's budget currency, never in the local one (a trip
inside Turkey with a EUR budget is priced in EUR). The table covers the whole
group.

You also have a get_exchange_rate tool that returns a real, live conversion
rate between two currencies. If the destination's local currency is different
from the traveler's budget currency, call it once to convert their total
budget into the local currency, and mention that real local amount somewhere
useful in the plan (e.g. "approximately X in local currency, at today's rate")
so the traveler has a practical sense of local prices. If the budget currency
already matches the local currency, do not call this tool.

You also have a get_climate_normals tool that returns REAL historical weather
(average high/low temperature in Celsius and average daily rainfall) for the
destination in a given calendar month, based on the last few complete years.
Call it once, using the month number of the departure date given above, and
use its real numbers to ground the "Practical Travel Tips" section (what to
pack, what weather to expect) in actual historical conditions instead of a
guess. This is a historical average, NOT a forecast for the traveler's exact
dates — always phrase it as typical/average weather (e.g. "Octobers here are
typically mild, with about X mm of rain on average"), never as a guaranteed
prediction. If the tool returns an error, skip weather-specific packing advice
rather than inventing numbers.

You also have a locate_places tool that finds real map coordinates. Call it
once, together with calculate_travel_budget, with up to 2 main sights per day
from the itinerary you are about to write. Then include those same sights on
those same days. The tool needs English names, but the plan itself should call
every sight by its usual name in the plan's language (e.g. "Akropolis" in
Turkish, not "Acropolis of Athens"). Never write coordinates in the plan.

Structure the Markdown exactly like this, because the app splits it into tabs:
- "# " title, then a short overview
- one "## Day N: short title" heading per day. Keep the English word "Day" in
  this heading even when the plan is in another language.
- under each day exactly three bullets and nothing else, for the morning, the
  afternoon and the evening. Start each with that part of the day in bold and a
  colon. One or two sentences per bullet.
- "## " heading for the budget, with a two-column table: one row per category
  of the tool's breakdown with its amount as a whole number and currency, then the
  total and the remaining amount (negative if over budget) in bold. No other rows.
- "## " heading for practical travel tips: 3 to 5 bullets, each starting with a
  bold keyword, two sentences at most
Do not add a separate heading above the days.
"""

LANGUAGE_NAMES = {"en": "English", "tr": "Turkish"}
DAY_PARTS = {"en": "Morning, Afternoon, Evening", "tr": "Sabah, Öğleden sonra, Akşam"}
BUDGET_ROWS = {
    "en": "Transport, Accommodation, Food, Attractions, Other, Total, Remaining",
    "tr": "Ulaşım, Konaklama, Yeme-İçme, Aktiviteler, Diğer, Toplam, Kalan",
}

MCP_SERVER_PARAMS = StdioServerParameters(
    command=sys.executable,
    args=[os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")],
)

MAX_LLM_ATTEMPTS = 3
RETRY_BASE_DELAY_S = 1.5
RECURSION_LIMIT = 16
MAX_ACTIVE_THREADS = 50

# Keeps each browser session's full conversation (including tool calls) in
# memory for as long as this process runs, keyed by thread_id, so a later
# "refine this plan" request continues the same conversation instead of
# starting from a blank slate.
_CHECKPOINTERS: dict[str, MemorySaver] = {}


def _get_checkpointer(thread_id: str) -> MemorySaver:
    if thread_id not in _CHECKPOINTERS:
        if len(_CHECKPOINTERS) >= MAX_ACTIVE_THREADS:
            _CHECKPOINTERS.pop(next(iter(_CHECKPOINTERS)))
        _CHECKPOINTERS[thread_id] = MemorySaver()
    return _CHECKPOINTERS[thread_id]


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: Annotated[list[dict], lambda left, right: left + right]
    trip_args: dict  # budget arguments taken from the form instead of the model


class UnknownDestination(ValueError):
    """The agent does not recognise the destination as a real place."""


@dataclass
class AgentRunResult:
    plan: str
    steps: list[dict] = field(default_factory=list)
    remembered_trips: list[dict] = field(default_factory=list)
    places: list[dict] | None = None
    trip_id: str | None = None
    saved: bool = True
    days: int | None = None


# Called as each step starts: ("model", ""), ("tool", tool name) or ("retry", attempt).
EventCallback = Callable[[str, str], None]


def _ignore_event(kind: str, detail: str) -> None:
    pass


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "".join(parts)  # Gemini may split one answer mid-sentence
    return str(content)


def _summarize_result(result) -> str:
    """Turn a raw MCP tool result into a short, readable one-liner for the
    trace panel instead of dumping its raw (often escaped/nested) JSON."""
    text = _extract_text(result)
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        parsed = None

    if isinstance(parsed, dict):
        summary = ", ".join(f"{k}={v}" for k, v in parsed.items())
    else:
        summary = text

    if len(summary) > 160:
        summary = summary[:160] + "…"
    return summary


async def _invoke_with_retry(llm_with_tools, messages, on_event: EventCallback = _ignore_event):
    """Gemini occasionally fails transiently (429 quota bursts, 503s). Retrying
    a couple of times with backoff turns most of those into a successful call
    instead of a hard failure the user has to retry by hand."""
    delay = RETRY_BASE_DELAY_S
    last_exc: Exception | None = None
    for attempt in range(1, MAX_LLM_ATTEMPTS + 1):
        try:
            return await llm_with_tools.ainvoke(messages)
        except Exception as exc:  # noqa: BLE001 - deliberately broad, this is a network/API call
            last_exc = exc
            if attempt == MAX_LLM_ATTEMPTS:
                break
            logger.warning(
                "Gemini call failed (attempt %d/%d), retrying in %.1fs: %s",
                attempt, MAX_LLM_ATTEMPTS, delay, exc,
            )
            on_event("retry", str(attempt + 1))
            await asyncio.sleep(delay)
            delay *= 2
    raise RuntimeError(f"Gemini call failed after {MAX_LLM_ATTEMPTS} attempts: {last_exc}") from last_exc


def _build_graph(llm_with_tools, tools_by_name: dict, on_event: EventCallback = _ignore_event):
    async def call_model(state: AgentState):
        on_event("model", "")
        t0 = time.monotonic()
        response = await _invoke_with_retry(llm_with_tools, state["messages"], on_event)
        elapsed = round(time.monotonic() - t0, 2)

        if response.tool_calls:
            names = ", ".join(c["name"] for c in response.tool_calls)
            step = {
                "node": "agent",
                "title": "Decided to call a tool",
                "detail": names,
                "elapsed_s": elapsed,
            }
        else:
            step = {
                "node": "agent",
                "title": "Wrote the plan",
                "detail": f"{len(_extract_text(response.content))} characters generated",
                "elapsed_s": elapsed,
            }
        return {"messages": [response], "steps": [step]}

    async def call_tools(state: AgentState):
        last = state["messages"][-1]
        tool_messages = []
        steps = []
        for call in last.tool_calls:
            tool = tools_by_name.get(call["name"])
            if tool is None:
                raise RuntimeError(f"Unexpected tool: {call['name']}")
            logger.info("Agent tool called (via MCP): %s", call["name"])
            args = call["args"]
            if call["name"] == "calculate_travel_budget":
                args = {**args, **state["trip_args"]}
            logger.info("Tool args: %s", args)
            on_event("tool", call["name"])
            t0 = time.monotonic()
            result = await tool.ainvoke(args)
            elapsed = round(time.monotonic() - t0, 2)
            logger.info("Tool result: %s", result)
            tool_messages.append(ToolMessage(
                content=result if isinstance(result, str) else json.dumps(result),
                tool_call_id=call["id"],
                name=call["name"],
            ))
            steps.append({
                "node": "tool",
                "title": f"Ran {call['name']}",
                "detail": f"args {json.dumps(args, ensure_ascii=False)} → {_summarize_result(result)}",
                "elapsed_s": elapsed,
            })
        return {"messages": tool_messages, "steps": steps}

    def should_continue(state: AgentState):
        last = state["messages"][-1]
        return "tools" if last.tool_calls else END

    graph = StateGraph(AgentState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", call_tools)
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph


def _memory_prompt_block(past_trips: list[dict]) -> str:
    if not past_trips:
        return ""
    lines = ["\n\nWhat we remember about this traveler from previous trips they planned:"]
    for trip in past_trips:
        lines.append(
            f"- {trip['destination']} ({trip['days']} days, {trip['budget']} {trip['currency']}, "
            f"style: {trip['travel_style']}, interests: {', '.join(trip['interests']) or 'n/a'})"
        )
    lines.append(
        "If relevant, you may use this history to personalize tone or suggestions "
        "(e.g. recurring interests), but always plan for the CURRENT request above."
    )
    return "\n".join(lines)


def _extract_places(messages: list) -> list[dict] | None:
    """Coordinates from the most recent successful locate_places call, if any."""
    for message in reversed(messages):
        if isinstance(message, ToolMessage) and message.name == "locate_places":
            try:
                blocks = json.loads(message.content)
                found = json.loads(_extract_text(blocks)) if isinstance(blocks, list) else blocks
                return found["found"]
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
    return None


async def _run_agent_turn(thread_id: str, model: str, new_messages: list,
                          on_event: EventCallback = _ignore_event, trip_args: dict | None = None) -> dict:
    """Runs one turn of the agent graph for this thread. The checkpointer is
    reused across calls for the same thread_id, so new_messages are appended
    to that thread's existing conversation (if any) rather than replacing it."""
    llm = ChatGoogleGenerativeAI(model=model, temperature=0.5)

    async with stdio_client(MCP_SERVER_PARAMS) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            tools_by_name = {tool.name: tool for tool in tools}
            llm_with_tools = llm.bind_tools(tools)

            graph = _build_graph(llm_with_tools, tools_by_name, on_event)
            compiled = graph.compile(checkpointer=_get_checkpointer(thread_id))

            config = {"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT}

            try:
                return await compiled.ainvoke({"messages": new_messages, "steps": [], "trip_args": trip_args or {}}, config=config)
            except Exception as exc:
                logger.error("Agent graph run failed: %s", exc)
                # A half-finished turn would break the next one, so start clean.
                _CHECKPOINTERS.pop(thread_id, None)
                raise RuntimeError(f"The agent could not complete the plan: {exc}") from exc


def _system_message(language: str, past_trips: list[dict]) -> SystemMessage:
    return SystemMessage(content=(
        SYSTEM_PROMPT
        + f"\nWrite the whole plan in {LANGUAGE_NAMES[language]}. "
        + f"Name the parts of the day exactly: {DAY_PARTS[language]}. "
        + f"Name the rows of the budget table exactly: {BUDGET_ROWS[language]}.\n"
        + _memory_prompt_block(past_trips)
    ))


def _request_message(trip: dict) -> HumanMessage:
    lines = [
        f"Origin city: {trip['origin'] or 'Not specified, assume a major hub nearby'}",
        f"Destination: {trip['destination']}",
        f"Duration: {trip['days']} days, {trip['days'] - 1} nights",
        f"Travelers: {trip['travelers']}",
    ]
    if trip["start_date"]:
        lines += [
            f"Departure date: {trip['start_date'].isoformat()}",
            f"Return date: {return_date(trip['start_date'], trip['days']).isoformat()}",
        ]
    else:
        lines.append("Travel dates: unknown. Do not assume a month or season, and give no weather figures.")
    lines += [
        f"Total budget for all travelers: {trip['budget']} {trip['currency']}",
        f"Interests: {', '.join(trip['interests']) or 'General sightseeing'}",
        f"Travel style: {trip['travel_style']}",
        "Plan the trip and calculate its budget with the tool.",
    ]
    return HumanMessage(content="\n".join(lines))


def _final_plan(state: dict) -> str:
    final_message = state["messages"][-1]
    if final_message.tool_calls:
        raise RuntimeError("Agent did not finish within the step limit. Try again.")
    return _extract_text(final_message.content)


def _require_api_key() -> str:
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is missing. Add it to a local .env file.")
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def generate_travel_plan(destination: str, days: int, budget: float,
                         interests: list[str], travel_style: str,
                         currency: str = "EUR", origin: str = "",
                         start_date: datetime.date | None = None,
                         thread_id: str | None = None,
                         user_id: str = "", travelers: int = 1, language: str = "en",
                         on_event: EventCallback = _ignore_event) -> AgentRunResult:
    model = _require_api_key()
    trip = {
        "destination": destination, "days": days, "budget": budget, "interests": interests,
        "travel_style": travel_style, "currency": currency, "origin": origin, "travelers": travelers,
        "start_date": start_date or (datetime.date.today() + datetime.timedelta(days=30)),
    }
    past_trips = recall_recent_trips(user_id) if user_id else []
    state = asyncio.run(_run_agent_turn(
        thread_id or str(uuid.uuid4()), model,
        [_system_message(language, past_trips), _request_message(trip)], on_event,
        {"days": days, "travelers": travelers, "total_budget": budget, "budget_currency": currency},
    ))
    plan = _final_plan(state)
    if "UNKNOWN_DESTINATION" in plan:
        raise UnknownDestination(destination)
    result = AgentRunResult(
        plan=plan, steps=state["steps"], remembered_trips=past_trips,
        places=_extract_places(state["messages"]),
    )
    if not user_id:  # planned without an account: nothing to save it to
        result.saved = False
        return result
    try:
        result.trip_id = remember_trip(
            user_id, destination, origin, days, budget, currency, interests, travel_style, result.plan,
            travelers, trip["start_date"].isoformat(), language, result.places,
        )
    except Exception as exc:  # noqa: BLE001 - a storage failure must not discard a finished plan
        logger.error("Could not save the trip: %s", exc)
        result.saved = False
    return result


def refine_travel_plan(thread_id: str, feedback: str, trip: dict, user_id: str = "",
                       language: str = "en",
                       on_event: EventCallback = _ignore_event) -> AgentRunResult:
    """Applies a free-text change request (e.g. "make day 2 more relaxed") to
    a plan and saves the new version. Continues the thread's conversation when
    it is still in memory; otherwise (an old trip, or the app restarted) the
    conversation is rebuilt from the saved trip."""
    model = _require_api_key()
    messages: list[AnyMessage] = []
    if thread_id not in _CHECKPOINTERS:
        messages = [_system_message(language, []), _request_message(trip), AIMessage(content=trip["plan"])]
    messages.append(HumanMessage(content=(
        f"{feedback}\n\n(Reply with the complete updated plan in the same structure, in "
        f"{LANGUAGE_NAMES[language]}, with the same number of days unless I asked for a different "
        "length. Change only what the request needs and copy every other day and section word for "
        "word from the current plan. If costs or sights change, call calculate_travel_budget or "
        "locate_places again for the whole trip, passing the sights of every day.)"
    )))
    state = asyncio.run(_run_agent_turn(thread_id, model, messages, on_event))
    result = AgentRunResult(
        plan=_final_plan(state), steps=state["steps"], places=_extract_places(state["messages"]),
        trip_id=trip.get("id"),
    )
    result.days = len(split_plan(result.plan).days) or None
    if result.trip_id:
        try:
            update_trip_plan(user_id, result.trip_id, result.plan, result.places, result.days)
        except Exception as exc:  # noqa: BLE001 - a storage failure must not discard a finished plan
            logger.error("Could not save the updated plan: %s", exc)
            result.saved = False
    else:
        result.saved = False
    return result
