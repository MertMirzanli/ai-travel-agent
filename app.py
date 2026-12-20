import datetime
import html
import uuid

import streamlit as st

from agent import generate_travel_plan, refine_travel_plan
from destination_tips import add_tip, get_tips
from links import booking_hotels_link, google_flights_link
from memory_store import has_planned_trip, recall_all_trips

st.set_page_config(page_title="AI Travel Planning Agent", page_icon="✈️", layout="wide")

st.markdown(
"""
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Work+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
.block-container { padding-top: 5rem; max-width: 1040px; margin-left: auto; margin-right: auto; }
html, body, [class*="css"] { font-family: 'Work Sans', sans-serif; }
h1, h2, h3 { font-family: 'Fraunces', Georgia, serif; font-weight: 600; letter-spacing: -0.01em; }
table { border-radius: 10px; overflow: hidden; box-shadow: 0 10px 24px -12px rgba(20,33,61,.25); }
thead tr th { background-color: #14213D !important; color: #FBFBF8 !important; }
tbody tr:nth-child(even) { background-color: #F2ECE0; }
.eyebrow { font-weight: 600; font-size: 0.78rem; letter-spacing: 0.12em; text-transform: uppercase; color: #C2410C; }
.hero-grid { display:flex; gap:2.5rem; align-items:center; padding: 1.5rem 0 1rem 0; flex-wrap: wrap; }
.hero-text { flex: 1.1; min-width: 300px; }
.hero-text h1 { font-size: 2.7rem; margin: 0.5rem 0 1rem 0; line-height: 1.12; }
.hero-text h1 em { font-style: italic; color: #C2410C; }
.hero-text p.lede { font-size: 1.08rem; color: #4A5568; max-width: 46ch; }
.hero-meta { display:flex; gap: 1.8rem; margin-top: 1.6rem; flex-wrap: wrap; }
.hero-meta div { font-size: 0.82rem; color: #4A5568; }
.hero-meta strong { display:block; font-family: 'Fraunces', serif; font-size: 1.4rem; color:#14213D; font-weight: 600; }
.preview-card { flex: 0.9; min-width: 280px; background:#fff; border:1px solid rgba(20,33,61,.13); border-radius: 20px; padding: 1.3rem 1.3rem 1.1rem 1.3rem; box-shadow: 0 30px 60px -28px rgba(20,33,61,.35); }
.preview-top { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom: 0.8rem; }
.preview-top .dest { font-family:'Fraunces',serif; font-size:1.2rem; font-weight:600; color:#14213D; }
.preview-top .route { font-size:0.78rem; color:#4A5568; margin-top:2px; }
.good-pill { background: rgba(46,196,182,.18); color:#0E7C6B; border-radius:999px; padding:4px 11px; font-size:0.72rem; font-weight:600; white-space:nowrap; }
.mini-budget { width:100%; border-collapse:collapse; font-size:0.82rem; }
.mini-budget td { padding: 6px 2px; border-bottom:1px solid rgba(20,33,61,.1); color:#4A5568; }
.mini-budget td:last-child { text-align:right; }
.mini-budget tr.total td { font-weight:700; color:#14213D; border-bottom:none; }
.mini-chip-row { display:flex; gap:8px; margin-top:0.9rem; }
.mini-chip { flex:1; text-align:center; border:1px solid rgba(20,33,61,.13); border-radius:10px; padding:7px; font-size:0.78rem; font-weight:600; color:#14213D; }
.steps-row { display:flex; gap:1.2rem; margin-top:0.5rem; flex-wrap: wrap; }
.step-card { flex:1; min-width:220px; background:#fff; border:1px solid rgba(20,33,61,.12); border-radius:16px; padding:1.3rem 1.2rem; box-shadow: 0 16px 32px -22px rgba(20,33,61,.3); }
.step-card .num { width:30px; height:30px; border-radius:50%; background:#F2ECE0; display:flex; align-items:center; justify-content:center; font-family:'Fraunces',serif; font-weight:600; color:#C2410C; margin-bottom:0.8rem; }
.step-card h3 { font-size:1.02rem; margin:0; }
.step-card p { color:#4A5568; font-size:0.88rem; margin-top:0.4rem; }
.page-head h1 { font-size: 2.1rem; margin: 0.4rem 0 0.5rem 0; }
.page-head p.lede { color:#4A5568; font-size:1.02rem; max-width:60ch; margin:0; }
.section-label { font-weight:600; font-size:0.74rem; letter-spacing:0.1em; text-transform:uppercase; color:#C2410C; margin: 0.2rem 0 0.7rem 0; }
.trip-summary { display:flex; flex-wrap:wrap; background:#fff; border:1px solid rgba(20,33,61,.13); border-radius:18px; overflow:hidden; box-shadow: 0 20px 40px -26px rgba(20,33,61,.3); margin-bottom: 1.6rem; }
.trip-summary .cell { flex:1; min-width:150px; padding: 1.1rem 1.3rem; border-right:1px solid rgba(20,33,61,.1); }
.trip-summary .cell:last-child { border-right:none; }
.trip-summary .cell .k { font-size:0.7rem; text-transform:uppercase; letter-spacing:0.08em; color:#4A5568; font-weight:600; }
.trip-summary .cell .v { font-family:'Fraunces',serif; font-size:1.12rem; color:#14213D; font-weight:600; margin-top:3px; }
.trace-timeline { position:relative; padding-left: 1.6rem; margin-top: 0.4rem; }
.trace-step { position:relative; padding-bottom: 1.35rem; }
.trace-step:last-child { padding-bottom: 0; }
.trace-step::before { content:''; position:absolute; left:-1.35rem; top:0.3rem; width:9px; height:9px; border-radius:50%; background:#C2410C; box-shadow: 0 0 0 3px rgba(194,65,12,.15); }
.trace-step::after { content:''; position:absolute; left:-1.11rem; top:1rem; bottom:-0.25rem; width:1px; background:rgba(20,33,61,.14); }
.trace-step:last-child::after { display:none; }
.trace-head { display:flex; align-items:center; gap:0.6rem; flex-wrap:wrap; }
.trace-kind { font-size:0.62rem; text-transform:uppercase; letter-spacing:0.07em; font-weight:700; padding:2px 8px; border-radius:999px; }
.trace-kind.agent { background: rgba(46,196,182,.18); color:#0E7C6B; }
.trace-kind.tool { background: rgba(194,65,12,.13); color:#C2410C; }
.trace-title { font-weight:600; color:#14213D; font-size:0.92rem; }
.trace-time { font-family: 'SFMono-Regular', Consolas, monospace; font-size:0.72rem; color:#4A5568; background:#F2ECE0; padding:1px 8px; border-radius:6px; margin-left:auto; }
.trace-detail { color:#4A5568; font-size:0.8rem; margin-top:0.3rem; font-family: 'SFMono-Regular', Consolas, monospace; line-height:1.5; word-break: break-word; }
.top-nav { display:flex; justify-content:flex-end; gap:0.6rem; margin-bottom:0.6rem; }
.trip-card-head { display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:0.4rem; }
.trip-card-head .dest { font-family:'Fraunces',serif; font-weight:600; font-size:1.08rem; color:#14213D; }
.trip-card-head .date { font-size:0.76rem; color:#4A5568; }
.tip-card .author { font-weight:600; color:#14213D; font-size:0.86rem; }
.tip-card .date { font-size:0.72rem; color:#4A5568; margin-left:0.5rem; }
</style>
""",
    unsafe_allow_html=True,
)

if "started" not in st.session_state:
    st.session_state.started = False
if "show_my_trips" not in st.session_state:
    st.session_state.show_my_trips = False
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

nav_left, nav_plan, nav_trips, nav_account = st.columns([4, 2, 2, 2])
with nav_plan:
    if st.button("✈️ Plan a trip", use_container_width=True):
        st.session_state.show_my_trips = False
        st.rerun()
with nav_trips:
    if st.button("📖 My trips", use_container_width=True):
        st.session_state.show_my_trips = True
        st.rerun()
with nav_account:
    if st.user.is_logged_in:
        if st.button(f"👤 {st.user.name or 'Account'}", use_container_width=True):
            st.logout()
    else:
        if st.button("Sign in", use_container_width=True):
            st.login()

needs_account = st.session_state.show_my_trips or st.session_state.started
if needs_account and not st.user.is_logged_in:
    st.markdown(
        '<p class="eyebrow">Sign in</p>'
        '<div class="page-head"><h1>Sign in to continue</h1>'
        '<p class="lede">An account means your trips are really saved to you — '
        "not to whoever opens this browser next — and that destination tips "
        "only come from travelers who actually planned that trip.</p></div>",
        unsafe_allow_html=True,
    )
    if st.button("Sign in with Google", type="primary"):
        st.login()
    st.stop()

user_id = st.user.email if st.user.is_logged_in else ""

if st.session_state.show_my_trips:
    st.markdown(
        '<p class="eyebrow">Your trips</p>'
        '<div class="page-head"><h1>Every trip you\'ve planned here</h1>'
        '<p class="lede">Saved to your account — sign in on any device to see '
        "them, not just this browser.</p></div>",
        unsafe_allow_html=True,
    )
    trips = recall_all_trips(user_id)
    if not trips:
        st.info("You haven't planned a trip yet. Click \"Plan a trip\" above to create your first one.")
    for trip in trips:
        with st.container(border=True):
            st.markdown(
                '<div class="trip-card-head">'
                f'<span class="dest">{html.escape(trip["destination"])}</span>'
                f'<span class="date">{html.escape(trip.get("created_at", ""))}</span>'
                "</div>",
                unsafe_allow_html=True,
            )
            st.caption(
                f"From {trip.get('origin') or '—'} · {trip['days']} days · "
                f"{trip['budget']} {trip['currency']} · {trip['travel_style']} · "
                f"{', '.join(trip['interests']) or 'General sightseeing'}"
            )
            if trip.get("plan"):
                with st.expander("View itinerary"):
                    st.markdown(trip["plan"])
elif not st.session_state.started:
    st.markdown(
"""
<p class="eyebrow">✈️ AI Travel Planning Agent</p>
<div class="hero-grid">
<div class="hero-text">
<h1>A full trip, planned <em>while the kettle boils.</em></h1>
<p class="lede">Tell it where you're flying from, where you're headed, and what
you care about. It writes the itinerary, works out the budget, and hands you
real flights and hotels to book yourself.</p>
<div class="hero-meta">
<div><strong>5</strong>budget categories costed</div>
<div><strong>2</strong>real booking sources</div>
<div><strong>&lt;1 min</strong>to a full itinerary</div>
</div>
</div>
<div class="preview-card">
<div class="preview-top">
<div>
<div class="dest">Lisbon, Portugal</div>
<div class="route">Istanbul → Lisbon · 5 nights</div>
</div>
<span class="good-pill">Within budget</span>
</div>
<table class="mini-budget">
<tr><td>Transport</td><td>€220</td></tr>
<tr><td>Accommodation</td><td>€125</td></tr>
<tr><td>Food</td><td>€150</td></tr>
<tr class="total"><td>Remaining of €600</td><td>€65</td></tr>
</table>
<div class="mini-chip-row">
<div class="mini-chip">✈️ Flights</div>
<div class="mini-chip">🏨 Hotels</div>
</div>
</div>
</div>
""",
        unsafe_allow_html=True,
    )
    _, center, _ = st.columns([1, 1, 1])
    with center:
        if st.button("Start Planning →", type="primary", use_container_width=True):
            st.session_state.started = True
            st.rerun()

    st.markdown(
"""
<div style="margin-top:2.8rem;">
<p class="eyebrow">How it works</p>
<h2 style="margin:0.4rem 0 1.2rem 0; font-size:1.7rem;">Three steps, one agent</h2>
</div>
<div class="steps-row">
<div class="step-card">
<div class="num">1</div>
<h3>Tell it the trip</h3>
<p>Origin, destination, dates, budget and the things you actually want to do.</p>
</div>
<div class="step-card">
<div class="num">2</div>
<h3>It plans and costs it</h3>
<p>A day-by-day itinerary with a budget broken into five real categories.</p>
</div>
<div class="step-card">
<div class="num">3</div>
<h3>You book it yourself</h3>
<p>Real, live flight and hotel search results — you complete the purchase on their site.</p>
</div>
</div>
""",
        unsafe_allow_html=True,
    )
else:
    header_col, back_col = st.columns([5, 1])
    with header_col:
        st.markdown(
            '<p class="eyebrow">Plan your trip</p>'
            '<div class="page-head"><h1>Where to, and with what budget?</h1>'
            '<p class="lede">Fill in the route and dates, set a budget, and pick what '
            'you\'re into — the agent does the rest.</p></div>',
            unsafe_allow_html=True,
        )
    with back_col:
        if st.button("← Back", use_container_width=True):
            st.session_state.started = False
            st.rerun()

    with st.container(border=True):
        with st.form("travel_form"):
            st.markdown('<p class="section-label">Route &amp; dates</p>', unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            with c1:
                origin = st.text_input("✈️ Flying from", placeholder="Istanbul, Turkey")
            with c2:
                destination = st.text_input("📍 Destination", placeholder="Tokyo, Japan")

            c3, c4 = st.columns(2)
            with c3:
                start_date = st.date_input(
                    "📅 Departure date",
                    value=datetime.date.today() + datetime.timedelta(days=30),
                    min_value=datetime.date.today(),
                )
            with c4:
                days = st.number_input("🗓️ Trip duration (days)", min_value=1, max_value=30, value=5)

            st.markdown(
                '<p class="section-label" style="margin-top:1.3rem;">Budget &amp; style</p>',
                unsafe_allow_html=True,
            )
            c5, c6 = st.columns(2)
            with c5:
                budget = st.number_input("💰 Total budget", min_value=1.0, value=600.0, step=50.0)
            with c6:
                currency = st.selectbox("💱 Currency", ["EUR", "USD", "TRY", "GBP"])
            travel_style = st.selectbox("🎒 Travel style", ["Budget", "Balanced", "Luxury"])

            st.markdown(
                '<p class="section-label" style="margin-top:1.3rem;">Interests</p>',
                unsafe_allow_html=True,
            )
            interests = st.multiselect(
                "❤️ What are you into?",
                ["Food", "Culture", "Shopping", "Nature", "History", "Adventure", "Nightlife", "Art"],
                default=["Food", "Culture", "Shopping"],
            )
            submitted = st.form_submit_button(
                "Generate Travel Plan →", type="primary", use_container_width=True
            )

    if submitted:
        if not destination.strip():
            st.error("Please enter a destination.")
        elif not origin.strip():
            st.error("Please enter your departure city (used for a realistic flight estimate).")
        else:
            with st.spinner("Your AI agent is creating a travel plan..."):
                try:
                    st.session_state.thread_id = str(uuid.uuid4())
                    result = generate_travel_plan(
                        destination.strip(), int(days), float(budget), interests,
                        travel_style, currency, origin.strip(), start_date,
                        thread_id=st.session_state.thread_id, user_id=user_id,
                    )
                    st.session_state.plan = result.plan
                    st.session_state.agent_steps = result.steps
                    st.session_state.remembered_trips = result.remembered_trips
                    st.session_state.destination = destination.strip()
                    st.session_state.origin = origin.strip()
                    st.session_state.start_date = start_date
                    st.session_state.return_date = start_date + datetime.timedelta(days=int(days))
                except Exception as exc:
                    st.error(f"Could not generate the plan: {exc}")
                    st.info("Check your API key, model access, and Gemini usage quota.")

    if st.session_state.get("plan"):
        st.divider()

        nights = (st.session_state.return_date - st.session_state.start_date).days
        st.markdown(
            '<div class="trip-summary">'
            f'<div class="cell"><div class="k">Destination</div><div class="v">{st.session_state.destination}</div></div>'
            f'<div class="cell"><div class="k">Route</div><div class="v">{st.session_state.origin} → {st.session_state.destination}</div></div>'
            f'<div class="cell"><div class="k">Dates</div><div class="v">{st.session_state.start_date.strftime("%b %d")} – {st.session_state.return_date.strftime("%b %d")}</div></div>'
            f'<div class="cell"><div class="k">Duration</div><div class="v">{nights} nights</div></div>'
            "</div>",
            unsafe_allow_html=True,
        )

        if st.session_state.get("remembered_trips"):
            past = st.session_state.remembered_trips
            destinations = ", ".join(t["destination"] for t in past)
            st.caption(f"🧠 Long-term memory: this agent also remembers planning {destinations} for you before.")

        st.markdown(f"### 🧭 Your Travel Plan: {st.session_state.get('destination', 'Trip')}")
        with st.container(border=True):
            st.markdown(st.session_state.plan)
        st.download_button(
            "⬇️ Download Plan (.md)",
            data=st.session_state.plan,
            file_name="travel_plan.md",
            mime="text/markdown",
        )

        st.markdown("#### 💬 Refine this plan")
        st.caption(
            "Ask for a change in plain words — the agent remembers this plan "
            "and will update it, not start over."
        )
        with st.form("refine_form", clear_on_submit=True):
            refine_text = st.text_input(
                "What would you like to change?",
                placeholder='e.g. "Make day 2 more relaxed" or "suggest a cheaper hotel area"',
                label_visibility="collapsed",
            )
            refine_submitted = st.form_submit_button("Update the plan")
        if refine_submitted:
            if not refine_text.strip():
                st.warning("Type what you'd like to change first.")
            else:
                with st.spinner("Updating your plan..."):
                    try:
                        refined = refine_travel_plan(st.session_state.thread_id, refine_text.strip())
                        st.session_state.plan = refined.plan
                        st.session_state.agent_steps = refined.steps
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not update the plan: {exc}")

        if st.session_state.get("agent_steps"):
            with st.expander("🧩 Agent trace — full execution log"):
                st.caption("Every reasoning step and tool call behind this plan, in the order it happened.")
                rows = []
                for step in st.session_state.agent_steps:
                    kind = html.escape(step["node"])
                    title = html.escape(step["title"])
                    detail = html.escape(step["detail"])
                    rows.append(
                        '<div class="trace-step">'
                        '<div class="trace-head">'
                        f'<span class="trace-kind {kind}">{kind}</span>'
                        f'<span class="trace-title">{title}</span>'
                        f'<span class="trace-time">{step["elapsed_s"]}s</span>'
                        '</div>'
                        f'<div class="trace-detail">{detail}</div>'
                        '</div>'
                    )
                st.markdown(f'<div class="trace-timeline">{"".join(rows)}</div>', unsafe_allow_html=True)

        st.divider()
        st.markdown("### 🧳 Book your trip")
        flights_url = google_flights_link(
            st.session_state.origin, st.session_state.destination,
            st.session_state.start_date, st.session_state.return_date,
        )
        hotels_url = booking_hotels_link(
            st.session_state.destination,
            st.session_state.start_date, st.session_state.return_date,
        )
        with st.container(border=True):
            st.caption(
                "These open real, pre-filled search results on Google Flights and "
                "Booking.com. This app does not book or charge anything itself — you "
                "review the real options and complete the purchase yourself, with your "
                "own payment details, on their site."
            )
            col1, col2 = st.columns(2)
            with col1:
                st.link_button("✈️ Search flights on Google Flights", flights_url, use_container_width=True)
            with col2:
                st.link_button("🏨 Search hotels on Booking.com", hotels_url, use_container_width=True)

        st.divider()
        st.markdown(f"### 🗣️ Community tips for {st.session_state.destination}")
        st.caption(
            "Tips are only ever posted by travelers whose own account actually "
            "planned a trip here — not opinions from people who've never been."
        )
        tips = get_tips(st.session_state.destination)
        if not tips:
            st.caption("No tips yet for this destination — be the first to leave one.")
        for tip in tips:
            with st.container(border=True):
                badge = " · ✓ Planned this trip" if tip.get("verified") else ""
                st.markdown(
                    '<div class="tip-card">'
                    f'<span class="author">{html.escape(tip["author"])}{badge}</span>'
                    f'<span class="date">{html.escape(tip["created_at"])}</span>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                st.write(tip["text"])

        if has_planned_trip(user_id, st.session_state.destination):
            with st.form("tip_form", clear_on_submit=True):
                tip_text = st.text_area("Share a tip for other travelers heading here")
                tip_submitted = st.form_submit_button("Post tip")
            if tip_submitted:
                if not tip_text.strip():
                    st.warning("Write something before posting.")
                else:
                    add_tip(st.session_state.destination, st.user.name or "A traveler", tip_text, verified=True)
                    st.success("Thanks — your tip is now visible to others planning this destination.")
                    st.rerun()
        else:
            st.caption(
                f"Plan a trip to {st.session_state.destination} with this agent to unlock "
                "leaving a tip here."
            )
