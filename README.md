# AI Travel Planning Agent

A Streamlit + Gemini + LangChain project for personalized travel itineraries
and budget estimation.

Built incrementally, sprint by sprint, by a 3-person team as part of an
Agile course project. See [`USER_STORIES.md`](USER_STORIES.md) for the full
product backlog behind every feature.

## Features

- Personalized day-by-day itinerary from a destination, duration, budget,
  interests and travel style.
- Itemized budget breakdown (accommodation, food, transport, attractions,
  other), calculated by a `calculate_travel_budget` tool served over **MCP
  (Model Context Protocol)** rather than bound directly in-process.
- A real, live currency conversion tool (`get_exchange_rate`) that the agent
  calls on its own judgment — only when the destination's local currency
  differs from the traveler's budget currency — to quote the budget in
  local money at today's actual rate.
- Real, live flight and hotel search links (Google Flights, Booking.com),
  pre-filled with the trip's origin, destination and dates.
- Download the generated plan as a Markdown file.
- A themed, modern Streamlit UI.
- An observable agent: an in-app "what did the agent actually do" panel
  shows every reasoning/tool step with timing, instead of a black box.
- Long-term memory across sessions: the agent recalls trips it planned for
  you before, even after the app has restarted.
- **Refine the plan in plain words**: after a plan is generated, ask for a
  change ("make day 2 more relaxed") and the agent updates it, continuing
  the same conversation instead of starting over.
- **My Trips page**: every trip you've planned (with its full itinerary) is
  saved and browsable later, so closing the tab doesn't lose it.
- **Community destination tips**: short, free-text tips other travelers left
  for a destination, visible to anyone planning the same place — no account
  needed to read or post.

## Architecture

The agent is a **LangGraph** state graph (`agent.py`), not a hand-rolled
`while` loop. It has two nodes:

- **`agent`** — calls Gemini (bound to the available tools) and decides
  whether to call a tool or produce the final plan.
- **`tools`** — executes whichever MCP tool(s) the model asked for.

A conditional edge loops `agent → tools → agent` until the model stops
requesting tools, then the graph ends. Every node run appends a structured
step (what happened, with what arguments/result, how long it took) to the
graph state; `app.py` renders that list in an expander so the agent's
reasoning is visible instead of opaque.

Tools are not bound directly in-process. Instead:

1. `agent.py` launches `mcp_server.py` as a subprocess (stdio transport) — a
   small [FastMCP](https://pypi.org/project/mcp/) server that exposes
   `calculate_travel_budget` and `get_exchange_rate` as MCP tools.
2. It opens an MCP `ClientSession` to that subprocess and lists its tools
   via `langchain-mcp-adapters`, turning them into LangChain-compatible
   tools that the LangGraph `tools` node can call.

This means the tools could be swapped for a remote MCP server, or reused by
any other MCP-compatible client, without changing the agent's graph or
prompting. Having two tools also means the model has a real choice to make:
`get_exchange_rate` is only called when the destination's local currency
differs from the traveler's budget currency — the trace panel shows exactly
when (and why) it decided to.

**Observability**: every graph step is logged and shown in the in-app trace
panel (see Features). The app also supports [LangSmith](https://smith.langchain.com)
tracing — a proper, external observability dashboard for every LLM call,
tool call and token — with zero code changes: set `LANGCHAIN_TRACING_V2=true`,
`LANGCHAIN_API_KEY` and `LANGCHAIN_PROJECT` in `.env` (see `.env.example`)
and LangChain/LangGraph pick them up automatically. It is entirely optional;
the app runs identically with those variables unset. Some LangSmith
workspaces live on a region-specific endpoint rather than the global
default — if tracing silently fails with 403 errors, check your
workspace's "Set up tracing" page for its `LANGSMITH_ENDPOINT` and set the
same value as `LANGCHAIN_ENDPOINT`.

**Memory** is split into two layers:

- *Short-term (conversation memory)*: each browser session's full
  conversation — the original request, every tool call, and the generated
  plan — is checkpointed in-memory (`MemorySaver`, keyed by a per-session
  `thread_id`) and kept for as long as the app keeps running. This is what
  makes "refine this plan" work: a follow-up request continues the same
  thread instead of starting a blank conversation, so the agent only
  changes what was asked and keeps the rest.
- *Long-term (cross-session memory)*: `memory_store.py` persists every trip
  (destination, dates, budget, interests, style, and the full generated
  plan) to a local `travel_memory.json` file. The next time a plan is
  generated — even in a brand new Streamlit session, possibly days later —
  the agent reads the last few trips and is told about them, the UI shows a
  note when it recognizes a returning traveler, and the My Trips page lists
  every saved trip with its itinerary.

**Robustness**: Gemini calls are retried up to 3 times with exponential
backoff before failing, since transient 429/503 errors are common on the
free tier; the UI still surfaces a clear error if every attempt fails.

## Setup (Windows PowerShell)

1. Install Python 3.10+.
2. Open a terminal in this folder.
3. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env` and add your own Gemini API key (Google AI
   Studio). Do not publish `.env`. Optionally also add a free
   [LangSmith](https://smith.langchain.com) API key to enable tracing.
6. Run:

   ```powershell
   streamlit run app.py
   ```

7. Open the local address shown in the terminal (usually
   http://localhost:8501).

## Project structure

- `app.py`: Streamlit welcome screen, trip-planning form, results, the
  refine-this-plan form, agent trace panel, download button, the "Book your
  trip" flight/hotel links, the My Trips page, and community destination
  tips.
- `agent.py`: the LangGraph agent — builds the graph, connects to the MCP
  server, binds its tools, runs the agent/tools loop with retries, and keeps
  each session's conversation checkpointed so a plan can be refined later.
- `memory_store.py`: long-term memory — reads/writes `travel_memory.json`
  (past trips and their full plans).
- `destination_tips.py`: community tips — reads/writes `destination_tips.json`.
- `mcp_server.py`: the MCP server exposing `calculate_travel_budget` and
  `get_exchange_rate`.
- `links.py`: builds real, pre-filled Google Flights / Booking.com search
  URLs from the trip's cities and dates.
- `requirements.txt`: Python dependencies.
- `.env.example`: API configuration template (no real secrets).
- `.streamlit/config.toml`: the app's color theme.
- `USER_STORIES.md`: the product backlog (user stories, acceptance
  criteria, priority and sprint mapping).

## Booking links

After a plan is generated, the app shows two buttons that open real, live
search results pre-filled with your dates and cities:

- **Google Flights** — real flight search results for your route/dates.
- **Booking.com** — real hotel search results for your destination/dates.

The app does not book or charge anything itself; you review the real options
and complete the purchase yourself, with your own payment details, on those
sites.

## Notes

- Generated itinerary text and the budget breakdown are the model's own
  estimates, not live or verified prices — only the Google Flights /
  Booking.com links show real, live results.
- The Gemini model used is configurable via the `GEMINI_MODEL` environment
  variable; Gemini API access may be subject to usage limits (the agent
  retries transient failures automatically before giving up).
- The agent logs its graph steps, MCP tool calls and results via Python's
  `logging` module.
- `travel_memory.json` (long-term memory) and `destination_tips.json`
  (community tips) are local, per-installation, and git-ignored — neither is
  committed to the repository.
- Conversation memory for "refine this plan" lives in the app process's
  memory only (not on disk); restarting the server starts every session's
  conversation fresh, though past trips themselves stay in `travel_memory.json`.
- `get_exchange_rate` calls [frankfurter.dev](https://frankfurter.dev), a
  free, keyless, real exchange-rate API (European Central Bank reference
  rates) — the conversion it returns is live, not an estimate.
