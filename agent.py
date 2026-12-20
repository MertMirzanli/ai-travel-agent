import asyncio
import datetime
import json
import logging
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from memory_store import recall_recent_trips, remember_trip

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

SYSTEM_PROMPT = """You are an AI Travel Planning Agent. Create realistic, helpful,
personalized travel plans. Your answer must include a day-by-day itinerary,
recommended activities and food, practical travel tips, and an estimated budget.
Use the given origin city and travel dates to make the flight cost estimate
realistic for that specific route and season (e.g. long-haul vs short-haul,
peak vs off-peak), but clearly state that all prices are estimates, not live
or verified. You MUST call calculate_travel_budget once with a realistic cost
breakdown, then present its actual result in a clear budget table. Respect the
requested budget as much as possible; if it is insufficient, explain that
honestly. Respond in English using Markdown. Currency values must use the
user's currency.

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
"""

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


@dataclass
class AgentRunResult:
    plan: str
    steps: list[dict] = field(default_factory=list)
    remembered_trips: list[dict] = field(default_factory=list)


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
        return "\n".join(parts)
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


async def _invoke_with_retry(llm_with_tools, messages):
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
            await asyncio.sleep(delay)
            delay *= 2
    raise RuntimeError(f"Gemini call failed after {MAX_LLM_ATTEMPTS} attempts: {last_exc}") from last_exc


def _build_graph(llm_with_tools, tools_by_name: dict):
    async def call_model(state: AgentState):
        t0 = time.monotonic()
        response = await _invoke_with_retry(llm_with_tools, state["messages"])
        elapsed = round(time.monotonic() - t0, 2)

        if response.tool_calls:
            names = ", ".join(c["name"] for c in response.tool_calls)
            step = {
                "node": "agent",
                "title": "Reasoned about the next step",
                "detail": f"Decided to call: {names}",
                "elapsed_s": elapsed,
            }
        else:
            step = {
                "node": "agent",
                "title": "Composed the final travel plan",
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
            logger.info("Tool args: %s", call["args"])
            t0 = time.monotonic()
            result = await tool.ainvoke(call["args"])
            elapsed = round(time.monotonic() - t0, 2)
            logger.info("Tool result: %s", result)
            tool_messages.append(ToolMessage(
                content=result if isinstance(result, str) else json.dumps(result),
                tool_call_id=call["id"],
            ))
            steps.append({
                "node": "tool",
                "title": f"Executed tool: {call['name']}",
                "detail": f"args {json.dumps(call['args'], ensure_ascii=False)} → {_summarize_result(result)}",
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


async def _run_agent_turn(thread_id: str, model: str, new_messages: list) -> dict:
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

            graph = _build_graph(llm_with_tools, tools_by_name)
            compiled = graph.compile(checkpointer=_get_checkpointer(thread_id))

            config = {"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT}

            try:
                return await compiled.ainvoke({"messages": new_messages, "steps": []}, config=config)
            except Exception as exc:
                logger.error("Agent graph run failed: %s", exc)
                raise RuntimeError(f"The agent could not complete the plan: {exc}") from exc


async def _generate_travel_plan_async(
    destination: str, days: int, budget: float, interests: list[str],
    travel_style: str, currency: str, origin: str, start_date: datetime.date,
    model: str, thread_id: str, user_id: str,
) -> AgentRunResult:
    return_date = start_date + datetime.timedelta(days=days)
    past_trips = recall_recent_trips(user_id)

    human_content = (
        f"Origin city: {origin or 'Not specified, assume a major hub nearby'}\n"
        f"Destination: {destination}\nDuration: {days} days\n"
        f"Departure date: {start_date.isoformat()}\n"
        f"Return date: {return_date.isoformat()}\n"
        f"Total budget: {budget} {currency}\n"
        f"Interests: {', '.join(interests) or 'General sightseeing'}\n"
        f"Travel style: {travel_style}\n"
        "Plan the trip and calculate its budget with the tool."
    )

    initial_messages = [
        SystemMessage(content=SYSTEM_PROMPT + _memory_prompt_block(past_trips)),
        HumanMessage(content=human_content),
    ]
    final_state = await _run_agent_turn(thread_id, model, initial_messages)

    final_message = final_state["messages"][-1]
    if final_message.tool_calls:
        raise RuntimeError("Agent did not finish within the step limit. Try again.")

    plan_text = _extract_text(final_message.content)
    remember_trip(user_id, destination, origin, days, budget, currency, interests, travel_style, plan_text)

    return AgentRunResult(plan=plan_text, steps=final_state["steps"], remembered_trips=past_trips)


async def _refine_travel_plan_async(thread_id: str, feedback: str, model: str) -> AgentRunResult:
    final_state = await _run_agent_turn(thread_id, model, [HumanMessage(content=feedback)])

    final_message = final_state["messages"][-1]
    if final_message.tool_calls:
        raise RuntimeError("Agent did not finish within the step limit. Try again.")

    return AgentRunResult(plan=_extract_text(final_message.content), steps=final_state["steps"])


def generate_travel_plan(destination: str, days: int, budget: float,
                         interests: list[str], travel_style: str,
                         currency: str = "EUR", origin: str = "",
                         start_date: datetime.date | None = None,
                         thread_id: str | None = None,
                         user_id: str = "") -> AgentRunResult:
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is missing. Add it to a local .env file.")

    start_date = start_date or (datetime.date.today() + datetime.timedelta(days=30))
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    thread_id = thread_id or str(uuid.uuid4())

    return asyncio.run(_generate_travel_plan_async(
        destination, days, budget, interests, travel_style, currency,
        origin, start_date, model, thread_id, user_id,
    ))


def refine_travel_plan(thread_id: str, feedback: str) -> AgentRunResult:
    """Continues an existing plan's conversation with a free-text change
    request (e.g. "make day 2 more relaxed"), reusing the full history the
    agent already built up for this thread_id."""
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is missing. Add it to a local .env file.")
    if thread_id not in _CHECKPOINTERS:
        raise RuntimeError("No existing plan found for this session to refine.")

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    return asyncio.run(_refine_travel_plan_async(thread_id, feedback, model))
