# AI Travel Planning Agent

A Streamlit + Gemini + LangGraph + MCP project for personalized travel itineraries
and budget estimation.

Built incrementally, sprint by sprint, by a 3-person team as part of an
Agile course project. See [`USER_STORIES.md`](USER_STORIES.md) for the full
product backlog behind every feature.

## Features

- Personalized day-by-day itinerary from a destination, duration, budget,
  interests and travel style.
- Itemized budget breakdown (accommodation, food, transport, attractions,
  other), calculated by a `calculate_travel_budget` tool served over **MCP
  (Model Context Protocol)** rather than bound directly in-process. The agent
  passes unit prices and the tool works out rooms, nights and people.
- A clear notice when the estimate is higher than the traveler's budget,
  instead of prices lowered to fit it. Destinations the agent does not
  recognize as a real place are refused.
- A real, live currency conversion tool (`get_exchange_rate`) that the agent
  calls to quote the budget in local money at today's actual rate.
- A real historical-weather tool (`get_climate_normals`) that looks up the
  destination's actual average temperature and rainfall for the month of
  travel, from the last few complete years, so packing advice is grounded
  in real climate data instead of a guess. It's always presented as a
  historical average, never as a forecast for the traveler's exact dates.
- A place lookup tool (`locate_places`) that gets the coordinates of the
  main sights from Wikipedia, so the plan can be shown on a map. It also
  reports sights of the same day that are more than 40 km apart, and the agent
  moves them before it writes the plan.
- Real places to eat (`find_venues`): restaurants and cafes within walking
  distance of each day's sights, from the listings of Wikivoyage's city and
  district pages. Places that are closed on that weekday are left out, and a
  museum that is closed on its day is reported, so the agent moves it.
- **A team of agents plans every new trip**: a coordinator makes the outline and
  writes a task for each specialist (route, guide, budget). They work at the
  same time with their own tools, and a writer puts the plan together.
- **The team learns**: what the checks find becomes a lesson for the agent it
  belongs to, and that agent gets it on later trips.
- **The agent checks its own plan**: before the traveler sees a plan, code
  checks the number of days, the budget table, places to eat, closed sights and
  sights no source knows. Problems go back to the agent once. The first plan is
  kept if the corrected one is worse or the model does not answer.
- Retrieval (RAG): `search_travel_guide` searches the destination's Wikivoyage
  guide and the stories travelers left on the Destinations page by meaning, so
  the plan can name real restaurants, markets and local advice. The guide is
  credited under the plan.
- Optional ticket prices: with a `TRAVELPAYOUTS_TOKEN`, the cheapest return
  flight recently found on Aviasales goes into the budget instead of the
  model's estimate, with a link to it.
- Flight and hotel search links (Google Flights, Booking.com), pre-filled
  with the trip's origin, destination, dates and number of travelers.
- Each day is shown as a card with a photo and a morning / afternoon / evening
  split, next to a map, the budget as bars and the usual weather. Each day
  links to its route in Google Maps. The plan can be downloaded as a PDF or as
  a calendar file (`.ics`).
- **Share a saved trip** with a read-only link. It shows the plan, dates and
  budget, not the account it belongs to. Deleting the trip closes the link.
- **Trip book**: the plan can be opened as a book. Each day is a page with its
  photo and programme, facing a 3D map of its stops. Every stop has a photo and
  a short introduction from Wikipedia, and the whole trip can be played.
- **Planning together**: a plan can be shared with a link. Neither the owner nor
  the friends need an account. Friends say whether the dates work and which
  sights they want to see, and can leave a note. The owner sees the answers on the plan and can have the agent update it with one button. Votes
  are counted in code; the agent only gets the result and the notes.
- Photos of cities and sights come from Wikipedia, with author and license
  credited at the bottom of the page.
- A real example plan (5 days in Tokyo) that visitors can open without
  creating one.
- City suggestions while typing in the From and To fields.
- Interface and plans in English or Turkish.
- Live progress: each model and tool call is listed on screen as it starts.
- Planning without an account: visitors can create a few plans before
  signing in. The open plan survives a page reload for up to a day, and moves
  to My Trips if the visitor signs in.
- An observable agent: an in-app "what did the agent actually do" panel
  shows every reasoning/tool step with timing, instead of a black box.
- Long-term memory across sessions: the agent recalls trips it planned for
  you before, even after the app has restarted.
- **Refine the plan in plain words**: after a plan is generated, ask for a
  change ("make day 2 more relaxed") and the agent updates it, continuing
  the same conversation instead of starting over. The saved trip is updated.
- **My Trips page**: every trip you've planned (with its full itinerary) is
  saved. You can open one to keep editing it, or delete it.
- **Destinations page**: a community photo-and-story board, one page per
  destination — browse a gallery of every place travelers have planned here,
  open one to see a photo wall and short stories. Only an account that has
  planned a trip there through this agent can add one. The app does not
  check whether that person actually went.
- **Google sign-in**: trips and destination memories are tied to a real
  account (via Streamlit's native `st.login()`), not a random browser
  session — sign in on any device and your trips follow you.

## Architecture

New trips are planned by a team of agents, a **LangGraph** state graph in `team.py`:

```mermaid
flowchart LR
    U[Traveler's form] --> C[Coordinator]
    C -->|task| R[Route agent]
    C -->|task| G[Guide agent]
    C -->|task| B[Budget agent]
    R --> W[Writer]
    G --> W
    B --> W
    W --> K{Check, code}
    K -->|closed sight| R
    K -->|other problem| W
    K --> L[Coach]
    L -.->|lessons for later trips| DB[(agent_lessons)]
    R <-->|MCP| T1[locate_places, find_venues]
    G <-->|MCP| T2[search_travel_guide = RAG, get_climate_normals]
    B <-->|MCP| T3[calculate_travel_budget, get_exchange_rate]
```

- **Coordinator**: decides the area and sights of every day and calls
  `assign_work` with a task of its own for each specialist. It has no other tools.
- **Route, guide and budget agents**: each has its own prompt, its own two
  tools and its own conversation. They run in parallel and answer with a short
  report. The route agent moves or drops sights that are closed, unknown or too far apart.
- **Writer**: writes the plan from the reports and the tool results. It has no tools.
- **Check**: code (`plan_check.py`), no model. A sight on a day it is closed goes
  back to the route agent, any other problem to the writer, once.
- **Coach**: only runs when the check found something or the route agent had to repair
  the coordinator's outline. It writes one general rule for the
  agent responsible. The rule is added to that agent's prompt on later trips, and
  the app counts how often the problem still comes back. If it does, the coach
  replaces the rule. It only sees a description without names, so nothing a web page or a
  traveler wrote can end up in the prompt of somebody else's trip.

The coordinator and the writer use `MODEL`, the rest `BACKUP_MODEL`, which has more
free requests. `AGENTS=single` in `.env` plans new trips with one agent instead.

Changes to a finished plan are made by a single agent that has every tool
(`agent.py`). Its graph has three nodes:

- **`agent`** — calls Gemini (bound to the available tools) and decides
  whether to call a tool or produce the final plan.
- **`tools`** — executes whichever MCP tool(s) the model asked for.
- **`check`** — checks the finished plan with code (`plan_check.py`), so it
  costs no model call unless there is something to correct.

A conditional edge loops `agent → tools → agent` until the model stops
requesting tools. The plan then goes to `check`, which ends the graph or sends
the plan back to `agent` once, with the problems it found. Every node run appends a structured
step (what happened, with what arguments/result, how long it took) to the
graph state; `app.py` renders that list in an expander so the agent's
reasoning is visible instead of opaque.

Tools are not bound directly in-process. Instead:

1. `agent.py` launches `mcp_server.py` as a subprocess (stdio transport) — a
   small [MCP](https://pypi.org/project/mcp/) server that exposes
   `calculate_travel_budget`, `get_exchange_rate`, `get_climate_normals`,
   `locate_places`, `find_venues` and `search_travel_guide` as MCP tools.
2. It opens an MCP `Client` to that subprocess, reads the tools' names,
   descriptions and JSON schemas from it and binds them to Gemini. The
   LangGraph `tools` node runs the requested tools through the same client,
   all at the same time.

This means the tools could be swapped for a remote MCP server, or reused by
any other MCP-compatible client, without changing the agent's graph or
prompting. The trace panel shows every call with its arguments and result.

**Retrieval**: `travel_guide.py` cuts a guide into passages, embeds them with
`gemini-embedding-2` and keeps the vectors on disk for 30 days. A question gets
the passages with the highest cosine similarity. The free tier embeds 100 texts
a minute; when that runs out, the guide is searched by words instead.

**Evaluation**: `python evals/evaluate.py` plans six trips with the real agent.
Code checks the rules that can be checked (tools used, number of days, total
copied from the tool, distances), and a second model grades route, fit, pace,
grounding and language from 1 to 5 (LLM-as-a-judge).
`evals/compare.py` compares one agent with the team, with and without lessons,
on the same ten trips. The lessons come from eight other trips.
The raw results are in `evals/compare/`; the guide passages in them are from
Wikivoyage (CC BY-SA 4.0).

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
  changes what was asked and keeps the rest. For a saved trip the conversation
  is also stored in Supabase (`trip_conversations`), so it survives a restart.
  If there is none (an older trip), it is rebuilt from the saved plan.
- *Long-term (cross-session memory)*: `memory_store.py` persists every trip
  (destination, dates, budget, interests, style, and the full generated
  plan) to a **Supabase Postgres** database (table `trips`), not a local
  file — so it survives app restarts and redeploys. The next time a plan is
  generated — even in a brand new Streamlit session, possibly days later, on
  any device — the agent reads the last few trips and is told about them,
  the UI shows a note when it recognizes a returning traveler, and the My
  Trips page lists every saved trip with its itinerary.

**Robustness**: plans are written by `gemini-helium`. Its free tier allows 20
requests a day, so when it is out of quota or busy the same
request goes to `gemini-3.5-flash-lite` instead. That one allows 15 requests a
minute, so requests over the limit wait for their turn (`rate_limit.py`). If both fail, the call is
retried up to 3 times with exponential backoff before the UI shows an error.
Days, travelers and budget reach the budget tool from the form, not from the
model.

**Accounts**: the app uses Streamlit's built-in `st.login()` / `st.user`
(OIDC, via Google) instead of a custom password system. My Trips and
Destinations require being signed in. Planning does not. A plan made without
an account is kept in the server's memory for up to a day, found again through
a random token in the browser's local storage, and saved to the account if the
visitor signs in; a server restart clears it. Guest plans are capped per session and per day
(`GUEST_RUNS_PER_SESSION`, `GUEST_RUNS_PER_DAY` in `app.py`) to protect the
Gemini quota.
The traveler's Google email is used as the `user_id` that scopes the `trips`
table and gates posts to `destination_entries` — so "My Trips" is genuinely
per-account (not per-browser), and a memory can only be posted by an account
that has `has_planned_trip()` that exact destination.
No password is ever handled by this app; see Setup for the one-time Google
Cloud OAuth client configuration this requires.

## Setup (Windows PowerShell)

1. Install Python 3.11+.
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
6. Set up Google sign-in (needed for saving trips; planning works without
   it):
   1. In [Google Cloud Console](https://console.cloud.google.com/apis/credentials),
      create a project, then go to **Google Auth Platform** and configure
      the OAuth consent screen (External, any app name, your own email as
      support/contact).
   2. Under **Clients**, create an OAuth client of type **Web application**,
      with an authorized redirect URI of `http://localhost:8501/oauth2callback`
      for local dev (add your deployed URL + `/oauth2callback` too, e.g.
      `https://your-app.streamlit.app/oauth2callback`, once deployed).
   3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`
      and fill in `client_id` / `client_secret` from that OAuth client, and
      any random string for `cookie_secret`. Never commit this file (it's
      git-ignored).
   4. While the consent screen is in **Testing** mode (the default), only
      Google accounts added as test users (Audience → Test users) can sign
      in. Publish to **Production** to let anyone sign in — they'll see a
      "Google hasn't verified this app" warning first, which is expected and
      harmless for an app that only requests basic profile/email access.
7. Set up Supabase (required — trips, destination stories and photos are
   stored here, not on local disk):
   1. Create a free project at [supabase.com](https://supabase.com).
   2. In the SQL Editor, run the two `create table` statements for `trips`
      and `destination_entries` (see their columns in `memory_store.py` and
      `destination_tips.py`), plus an index on each table's lookup column.
      For an existing `trips` table, run `migrations/001_trip_details.sql`
      **before** deploying this version, otherwise new trips cannot be saved.
      Then run `migrations/002_trip_opinions.sql`, which adds the table for the
      answers of friends. Without it that part stays hidden.
      `migrations/003_trip_conversations.sql` adds the table that keeps the
      agent's conversation about a saved trip.
      `migrations/004_agent_lessons.sql` adds the table for what the team learned.
      Without it new lessons are kept in a file, which is lost when the app is redeployed,
      and the team starts again from the lessons in `lessons.py`.
   3. In Storage, create a **public** bucket named `destination-photos`
      (5 MB file size limit recommended, to match `MAX_PHOTO_BYTES`).
   4. In Project Settings → API Keys, copy the Project URL and the
      **secret** key (service-role equivalent — privileged, never expose it
      to a browser) into `.env` as `SUPABASE_URL` and `SUPABASE_SERVICE_KEY`.
8. Run:

   ```powershell
   streamlit run app.py
   ```

9. Open the local address shown in the terminal (usually
   http://localhost:8501).

## Project structure

- `app.py`: Streamlit welcome screen, trip-planning form, results, the
  refine-this-plan form, agent trace panel, download button, the "Book your
  trip" flight/hotel links, the My Trips page, and the Destinations page.
- `agent.py`: the LangGraph agent — builds the graph, connects to the MCP
  server, binds its tools, runs the agent/tools loop with retries, and keeps
  each session's conversation checkpointed so a plan can be refined later.
- `team.py`: the team of agents that plans a new trip.
- `lessons.py`: stores what the team learned and how often it helped.
- `rate_limit.py`: keeps the app under the requests per minute of the free tier.
- `memory_store.py`: long-term memory — reads/writes the Supabase `trips`
  table (past trips and their full plans), scoped per signed-in account.
- `destination_tips.py`: the Destinations page's data layer — reads/writes
  the Supabase `destination_entries` table (text stories) and uploads
  photos to the `destination-photos` Supabase Storage bucket.
- `mcp_server.py`: the MCP server exposing `calculate_travel_budget`,
  `get_exchange_rate`, `get_climate_normals`, `locate_places`, `find_venues`
  and `search_travel_guide`.
- `venues.py`: reads Wikivoyage's listings and opening hours for `find_venues`.
- `plan_check.py`: the rules a finished plan has to pass.
- `travel_guide.py`: the retrieval behind `search_travel_guide`.
- `ticket_prices.py`: looks up the cheapest return flight for the trip.
- `conversations.py`: reads/writes the `trip_conversations` table.
- `evals/evaluate.py`: evaluates the agent on six trips.
- `evals/compare.py`: one agent against the team, with statistics.
- `sharing.py`: signs and checks the links of shared trips. The signature uses
  `SUPABASE_SERVICE_KEY`, so changing that key ends every link made before.
- `opinions.py`: what friends think of a shared plan — reads/writes the
  `trip_opinions` table, counts the votes and words the request to the agent.
- `calendar_export.py`: turns a plan into an `.ics` file, one event per day.
- `plan_view.py`: splits the plan's Markdown into overview, days, parts of the
  day and budget rows.
- `photos.py`: finds city and sight photos, their credits and short
  introductions on Wikipedia.
- `trip_book.py`: lays a plan out as the pages of the trip book. `trip_book.js`
  and `trip_book.css` draw it, with MapLibre GL JS and OpenFreeMap maps.
- `style.css`: the look of every page.
- `static/`: photos and credits (`CREDITS.md`) for the home page.
- `sample_trip.json`: the example Tokyo plan in English and Turkish.
- `pdf_export.py`: turns a plan into a PDF, using the fonts in `fonts/`.
- `i18n.py`: every interface text in English and Turkish.
- `migrations/`: SQL to run in Supabase when the schema changes.
- `cities.py`: the cities suggested in the From and To fields, in both
  languages. `city_picker.js` draws the list; other places can still be typed.
- `links.py`: builds real, pre-filled Google Flights / Booking.com search
  URLs from the trip's cities and dates, and Google Maps links for each day.
- `requirements.txt`: Python dependencies.
- `.env.example`: API configuration template (no real secrets).
- `.streamlit/config.toml`: theme colors, fonts and static file serving.
- `.streamlit/secrets.toml.example`: template for the Google OAuth
  credentials `st.login()` needs (copy to `secrets.toml`, never commit it).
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
  estimates, not live or verified prices, except a ticket price listed under
  Sources, which was recently found on Aviasales. The Google Flights /
  Booking.com links show real, live results.
- The Gemini models are set by `MODEL` and `BACKUP_MODEL` in `agent.py`.
- The agent logs its graph steps, MCP tool calls and results via Python's
  `logging` module.
- Trips, destination stories and photos are **not** stored on local disk —
  they live in a Supabase Postgres database and Storage bucket, so they
  survive app restarts and redeploys (unlike a plain local JSON file would
  on Streamlit Community Cloud's ephemeral filesystem).
- `search_travel_guide` sends the city name to Wikivoyage, and the queries,
  guide passages and traveler stories to Gemini's embedding API.
- `locate_places` sends the names of the sights to Wikipedia's public API in
  one request. Sights without a Wikipedia location are left off the map.
  `photos.py` sends destination and sight names there too, to find photos.
- The `trips` table stores each traveler's email in plain text as the
  row's `user_id` — acceptable for this project's scope, but it is real
  personal data, not encrypted at rest.
- `.streamlit/secrets.toml` holds the Google OAuth client secret and must
  never be committed; it is git-ignored. On Streamlit Community Cloud, set
  the same `[auth]` keys, plus `SUPABASE_URL` and `SUPABASE_SERVICE_KEY`,
  under the app's own Secrets settings instead (with `redirect_uri`
  pointing at the deployed URL, not localhost).
- Uploaded destination photos go straight to Supabase Storage (public
  bucket `destination-photos`) and are capped at 5 MB each, enforced both
  client-side and by the bucket's own size limit.
- `SUPABASE_SERVICE_KEY` is a privileged key that bypasses Row Level
  Security — it must only ever be used server-side (as this app does via
  `.env` / Streamlit secrets), never shipped to a browser.
- `get_exchange_rate` calls [frankfurter.dev](https://frankfurter.dev), a
  free, keyless, real exchange-rate API (European Central Bank reference
  rates) — the conversion it returns is live, not an estimate.
- `get_climate_normals` calls [Open-Meteo](https://open-meteo.com)'s free,
  keyless geocoding and historical-weather APIs. It averages the last 3
  complete calendar years for the departure month — a real historical
  average, not a forecast for the traveler's specific dates (no weather API
  can predict months ahead), and the agent is instructed to phrase it that
  way.
