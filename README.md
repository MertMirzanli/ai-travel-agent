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
- Real, live flight and hotel search links (Google Flights, Booking.com),
  pre-filled with the trip's origin, destination and dates.
- Download the generated plan as a Markdown file.
- A themed, modern Streamlit UI.

## Architecture

`agent.py` does not call `calculate_travel_budget` directly. Instead it:

1. Launches `mcp_server.py` as a subprocess (stdio transport) — a small
   [FastMCP](https://pypi.org/project/mcp/) server that exposes
   `calculate_travel_budget` as an MCP tool.
2. Opens an MCP `ClientSession` to that subprocess and lists its tools via
   `langchain-mcp-adapters`, turning them into LangChain-compatible tools.
3. Binds those tools to the Gemini model exactly as it would any other
   LangChain tool, and runs the same tool-calling loop as before.

This means the budget tool could be swapped for a remote MCP server, or
reused by any other MCP-compatible client, without changing the agent's
prompting or control flow.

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
   Studio). Do not publish `.env`.
6. Run:

   ```powershell
   streamlit run app.py
   ```

7. Open the local address shown in the terminal (usually
   http://localhost:8501).

## Project structure

- `app.py`: Streamlit welcome screen, trip-planning form, results, download
  button, and the "Book your trip" flight/hotel links.
- `agent.py`: Gemini/LangChain agent — builds the prompt, connects to the
  MCP server, binds its tools, and runs the tool-calling loop.
- `mcp_server.py`: the MCP server exposing `calculate_travel_budget`.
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
  variable; Gemini API access may be subject to usage limits.
- The agent logs its MCP tool calls and results via Python's `logging`
  module.
