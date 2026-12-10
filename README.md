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
  other) via a `calculate_travel_budget` tool the agent calls itself.
- Real, live flight and hotel search links (Google Flights, Booking.com),
  pre-filled with the trip's origin, destination and dates.
- Download the generated plan as a Markdown file.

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
- `agent.py`: Gemini/LangChain agent — builds the prompt, binds the budget
  tool, and runs the tool-calling loop.
- `tools.py`: `calculate_travel_budget` tool.
- `links.py`: builds real, pre-filled Google Flights / Booking.com search
  URLs from the trip's cities and dates.
- `requirements.txt`: Python dependencies.
- `.env.example`: API configuration template (no real secrets).
- `USER_STORIES.md`: the product backlog (user stories, acceptance
  criteria, priority and sprint mapping).

## Notes

- Generated itinerary text and the budget breakdown are the model's own
  estimates, not live or verified prices — only the Google Flights /
  Booking.com links show real, live results.
- The app does not book or charge anything itself; the traveler completes
  any purchase on the provider's own site.
- The Gemini model used is configurable via the `GEMINI_MODEL` environment
  variable; Gemini API access may be subject to usage limits.
