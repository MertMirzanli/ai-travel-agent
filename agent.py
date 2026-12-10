import asyncio
import datetime
import json
import logging
import os
import sys

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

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
"""

MCP_SERVER_PARAMS = StdioServerParameters(
    command=sys.executable,
    args=[os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")],
)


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


async def _generate_travel_plan_async(messages: list, model: str) -> str:
    llm = ChatGoogleGenerativeAI(model=model, temperature=0.5)

    async with stdio_client(MCP_SERVER_PARAMS) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            tools_by_name = {tool.name: tool for tool in tools}
            llm_with_tools = llm.bind_tools(tools)

            for _ in range(5):
                response = await llm_with_tools.ainvoke(messages)
                messages.append(response)
                if not response.tool_calls:
                    return _extract_text(response.content)

                for call in response.tool_calls:
                    tool = tools_by_name.get(call["name"])
                    if tool is None:
                        raise RuntimeError(f"Unexpected tool: {call['name']}")
                    logger.info("Agent tool called (via MCP): %s", call["name"])
                    logger.info("Tool args: %s", call["args"])
                    result = await tool.ainvoke(call["args"])
                    logger.info("Tool result: %s", result)
                    messages.append(ToolMessage(
                        content=result if isinstance(result, str) else json.dumps(result),
                        tool_call_id=call["id"],
                    ))

    raise RuntimeError("Agent did not finish within the tool-call limit. Try again.")


def generate_travel_plan(destination: str, days: int, budget: float,
                         interests: list[str], travel_style: str,
                         currency: str = "EUR", origin: str = "",
                         start_date: datetime.date | None = None) -> str:
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is missing. Add it to a local .env file.")

    start_date = start_date or (datetime.date.today() + datetime.timedelta(days=30))
    return_date = start_date + datetime.timedelta(days=days)
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=(
            f"Origin city: {origin or 'Not specified, assume a major hub nearby'}\n"
            f"Destination: {destination}\nDuration: {days} days\n"
            f"Departure date: {start_date.isoformat()}\n"
            f"Return date: {return_date.isoformat()}\n"
            f"Total budget: {budget} {currency}\n"
            f"Interests: {', '.join(interests) or 'General sightseeing'}\n"
            f"Travel style: {travel_style}\n"
            "Plan the trip and calculate its budget with the tool."
        )),
    ]

    return asyncio.run(_generate_travel_plan_async(messages, model))
