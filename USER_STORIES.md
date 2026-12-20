# Product Backlog — User Stories

Customer: **TravelWise** (a small travel agency) — wants an AI assistant that
gives its customers an instant personal itinerary and budget estimate.

Format: `As a <role>, I want <goal>, so that <benefit>.`
Priority uses MoSCoW (Must / Should / Could / Won't). Points use a 1-5 scale
(rough relative effort, not hours). Status reflects the real board as of
today (20 Dec 2026).

---

## Epic 1 — Core Trip Planning (Sprint 1–2)

### US-1: Create a trip request
As a **traveler**, I want to enter my destination, trip duration, budget,
interests and travel style, so that the AI can generate a plan personalized
to me.

- **Acceptance criteria**
  - Form has: destination, trip duration (1–30 days), total budget, currency,
    interests (multi-select), travel style (Budget / Balanced / Luxury).
  - Submitting with an empty destination shows a validation error and does
    not call the AI.
  - Submitting a valid form returns a day-by-day itinerary.
- **Priority:** Must · **Points:** 5 · **Sprint:** 1 · **Status:** ✅ Done
- **Linked issues:** #1, #2

### US-2: Get a practical, usable itinerary
As a **traveler**, I want the itinerary to include concrete activities,
food recommendations and practical tips for each day, so that I can follow
it without doing extra research myself.

- **Acceptance criteria**
  - Each day lists specific activities and at least one food recommendation.
  - Plan includes a general "practical tips" section (transport, timing,
    etc.).
- **Priority:** Must · **Points:** 3 · **Sprint:** 1 · **Status:** ✅ Done
- **Linked issues:** #2

### US-3: See a itemized cost breakdown
As a **traveler**, I want to see my trip's cost broken down by category
(accommodation, food, transport, attractions, other), so that I understand
where my money goes instead of seeing one lump estimate.

- **Acceptance criteria**
  - Budget table shows all 5 categories, their subtotal, the total, and the
    remaining budget.
  - The underlying calculation never accepts negative costs or a negative
    total budget (returns an explicit error instead).
- **Priority:** Must · **Points:** 5 · **Sprint:** 2 · **Status:** ✅ Done
- **Linked issues:** #18

### US-4: Know when my budget isn't enough
As a **traveler**, I want to be told clearly when my budget is insufficient
for the trip I asked for, so that I can adjust my expectations instead of
getting a plan I can't actually afford.

- **Acceptance criteria**
  - When remaining budget is negative, the plan explicitly says the budget
    is insufficient and explains why (in the same response, not a separate
    error).
- **Priority:** Should · **Points:** 2 · **Sprint:** 2 · **Status:** ✅ Done
- **Linked issues:** #18, #19

### US-5 (technical): Correctly parse the model's response
As a **developer**, I want the agent's text output parsed correctly no
matter what format the model returns (plain string or a list of content
blocks), so that the UI never shows raw Python data instead of readable
text.

- **Acceptance criteria**
  - A helper converts both string and list-of-blocks model responses into
    plain Markdown text before display.
  - Tested against at least one model that returns each format.
- **Priority:** Must · **Points:** 3 · **Sprint:** 2 · **Status:** ✅ Done
- **Linked issues:** #19

### US-6: Download my plan
As a **traveler**, I want to download my generated plan as a file, so that
I can keep or share it without needing the app open.

- **Acceptance criteria**
  - A "Download Plan (.md)" button saves the itinerary as a Markdown file.
- **Priority:** Could · **Points:** 1 · **Sprint:** 1 · **Status:** ✅ Done
- **Linked issues:** #1

---

## Epic 2 — Reliability (Sprint 3)

### US-7: Keep working when the AI provider has issues
As a **traveler**, I want the app to stay usable even if the underlying AI
model is unavailable, deprecated, or rate-limited, so that I don't just see
a crash with no explanation.

- **Acceptance criteria**
  - API/quota/model errors are caught and shown as a clear, friendly message
    (not a raw stack trace).
  - The AI model used is configurable via an environment variable, so it
    can be swapped without a code change.
- **Priority:** Must · **Points:** 5 · **Sprint:** 3 · **Status:** ✅ Done

### US-8: Get a helpful hint when something goes wrong
As a **traveler**, I want a hint about what to check (API key, model access,
usage quota) when plan generation fails, so that I'm not stuck guessing.

- **Acceptance criteria**
  - On failure, the app shows a one-line hint pointing at the most likely
    causes.
- **Priority:** Should · **Points:** 2 · **Sprint:** 3 · **Status:** ✅ Done

---

## Epic 3 — Real Booking Links (Sprint 4)

### US-9: Find real flights for my trip
As a **traveler**, I want a direct link to real, live flight search results
for my exact route and dates, so that I can check actual prices without
leaving the app or retyping my trip details.

- **Acceptance criteria**
  - A "Search flights on Google Flights" button opens a pre-filled search
    with the traveler's origin, destination and dates.
  - Clicking it returns real, live results (not placeholder data).
- **Priority:** Must · **Points:** 5 · **Sprint:** 4 · **Status:** ✅ Done

### US-10: Find real hotels for my trip
As a **traveler**, I want a direct link to real hotel search results for my
destination and dates, so that I can compare and book accommodation myself.

- **Acceptance criteria**
  - A "Search hotels on Booking.com" button opens a pre-filled search with
    the traveler's destination and check-in/check-out dates.
- **Priority:** Must · **Points:** 3 · **Sprint:** 4 · **Status:** ✅ Done

### US-11: Understand that booking happens on the provider's site
As a **traveler**, I want it to be clear that this app does not book or
charge anything itself, so that I know exactly where I'll enter my payment
details and who is responsible for the booking.

- **Acceptance criteria**
  - The booking section's copy explicitly states the app does not book or
    charge anything; the traveler completes the purchase on the provider's
    own site.
- **Priority:** Should · **Points:** 1 · **Sprint:** 4 · **Status:** ✅ Done

---

## Epic 4 — Delivery & Documentation (Sprint 5)

### US-12: Get the project running on my own machine
As a **new contributor**, I want clear setup instructions and a documented
project structure, so that I can install and run the app without asking
someone else for help.

- **Acceptance criteria**
  - README covers: prerequisites, virtual environment setup, dependency
    install, `.env` configuration, run command, and a project structure
    overview.
- **Priority:** Should · **Points:** 2 · **Sprint:** 5 · **Status:** ✅ Done

---

## Epic 5 — Agent Architecture & Observability (Sprint 10)

### US-22 (technical): Rebuild the agent's control loop on a real framework
As a **developer**, I want the agent's tool-calling loop rebuilt on
LangGraph's state graph instead of a hand-rolled loop, so that looping,
retries and state are handled by a tested framework rather than ad-hoc code.

- **Acceptance criteria**
  - `agent.py` runs a LangGraph `StateGraph` with `agent` and `tools`
    nodes, looping until the model stops requesting tools.
  - Transient Gemini failures (429/503) retry with backoff instead of
    failing the whole run.
- **Priority:** Must · **Points:** 5 · **Sprint:** 10 · **Status:** ✅ Done

### US-23: See what the agent actually did, step by step
As a **traveler**, I want to see what the agent did to build my plan —
not a black box — so that I can trust and understand the result.

- **Acceptance criteria**
  - An in-app trace panel lists every reasoning/tool step with a short
    description and timing.
  - Tool results are summarized into a short, readable line instead of
    raw, nested JSON.
- **Priority:** Should · **Points:** 3 · **Sprint:** 10 · **Status:** ✅ Done

### US-24: Have the agent remember my past trips
As a **returning traveler**, I want the agent to recall trips it planned
for me before, so that a new plan can be personalized to my recurring
interests.

- **Acceptance criteria**
  - Past trips for the same user are recalled and passed to the agent as
    context before it plans a new one.
  - The agent may use this history to personalize tone or suggestions,
    but always plans for the current request first.
- **Priority:** Could · **Points:** 3 · **Sprint:** 10 · **Status:** ✅ Done

---

## Epic 6 — Accounts & Community (Sprint 12)

### US-17: Sign in with my Google account
As a **traveler**, I want to sign in with my Google account, so that my
trips are saved to me personally instead of just to this browser.

- **Acceptance criteria**
  - A "Sign in" button starts Google OAuth sign-in.
  - Once signed in, the nav shows the traveler's name instead of "Sign in".
  - Planning a trip, viewing My Trips, and posting a destination memory all
    require being signed in first.
- **Priority:** Must · **Points:** 5 · **Sprint:** 12 · **Status:** ✅ Done

### US-18: See every trip I've ever planned, from any device
As a **traveler**, I want My Trips to show every trip tied to my account
rather than just this browser, so that I can find a past plan again from
any device.

- **Acceptance criteria**
  - My Trips lists every trip whose account matches the signed-in
    traveler's Google account, oldest-saved last.
  - Each trip expands to show its full original itinerary.
- **Priority:** Must · **Points:** 3 · **Sprint:** 12 · **Status:** ✅ Done

### US-19: Share photos and stories about a destination I've actually been to
As a **traveler**, I want a dedicated Destinations page where I can post
photos and short stories about a place I've planned a trip to, so that
other travelers see real impressions instead of generic marketing copy.

- **Acceptance criteria**
  - A "Destinations" page lists every destination with at least one
    planned trip, showing a cover photo and trip count.
  - Opening a destination shows a photo wall and text stories from
    travelers who've been there.
  - Posting a photo or story is gated: only an account that has planned a
    trip to that exact destination can post, and its entry carries a
    "Verified — planned this trip" badge.
- **Priority:** Should · **Points:** 5 · **Sprint:** 12 · **Status:** ✅ Done

### US-20 (technical): Persist trips and destination memories beyond the app's own disk
As a **developer**, I want trip and destination data stored in a real
database and object storage instead of local files, so that data survives
app restarts and redeploys on Streamlit Community Cloud's ephemeral
filesystem.

- **Acceptance criteria**
  - Trips and destination entries live in a Supabase Postgres database;
    uploaded photos live in Supabase Storage with a public URL.
  - All existing behavior (per-account scoping, the "planned this trip"
    posting gate) works unchanged against the new storage layer.
  - Unit tests run fully offline against a fake Supabase client — no live
    credentials needed to run the suite.
- **Priority:** Must · **Points:** 5 · **Sprint:** 12 · **Status:** ✅ Done

---

## Epic 7 — Richer Agent Tooling (Sprint 13)

### US-21: Get packing advice grounded in real weather, not a guess
As a **traveler**, I want the plan's packing tips to reflect what the
weather there is actually usually like in that month, so that "pack for
the weather" advice is based on real data instead of the model's generic
guess.

- **Acceptance criteria**
  - A `get_climate_normals` MCP tool returns real average high/low
    temperature and average daily rainfall for the destination and the
    departure month, computed from the last 3 complete calendar years
    (via Open-Meteo's free, keyless geocoding + historical-weather APIs).
  - The agent calls it once per plan and uses the real numbers in the
    "Practical Travel Tips" section.
  - It is always phrased as a historical average ("typically", "on
    average"), never as a guaranteed forecast for the traveler's exact
    dates — no weather API can predict months ahead, so the plan must not
    imply it can.
  - If the destination can't be geocoded or no historical data is found,
    the tool returns an error and the agent skips weather-specific advice
    rather than inventing numbers.
- **Priority:** Should · **Points:** 3 · **Sprint:** 13 · **Status:** ✅ Done

---

## Backlog — not yet scheduled (post-Sprint-13)

These are known, deliberately out of scope for Sprints 1–5:

- **US-13:** As a developer, I want the agent's tools exposed over MCP
  instead of being bound directly in-process, so that other MCP-compatible
  clients could reuse them. *(Delivered in Sprint 7 — MCP Entegrasyonu;
  `calculate_travel_budget` and `get_exchange_rate` are served over MCP and
  consumed by `agent.py` as an MCP client.)*
- **US-14:** As a traveler, I want the budget breakdown itself to use real,
  live prices (not the model's trained-in estimate), so that the numbers
  are verified, not just plausible. *(Partially delivered: `get_exchange_rate`
  grounds the budget in a real, live conversion rate; per-line item prices
  — flights, hotels — remain model estimates, with real booking links to
  verify them. Full line-item pricing remains backlog.)*
- **US-15:** As a traveler, I want a more polished, modern interface.
  *(Delivered incrementally across Sprints 6, 8 and 9 — theme and hero,
  typography system, and form/result page redesign — then rebuilt from
  scratch in Sprint 13 with a warm "travel journal" palette across the
  whole site, plus the Destinations page's scrapbook-style cards in
  Sprint 12.)*
- **US-16:** As a traveler, I want to reach the app on a permanent public
  URL rather than a developer's local machine. *(Partially delivered via a
  Streamlit Community Cloud deployment; a fuller production deployment
  remains backlog.)*

---

*Maintained by Mert Mirzanlı (Product Owner / Scrum Master role) on behalf
of the team. Updated as of Sprint 13, 20 Dec 2026.*
