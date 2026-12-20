import datetime
import html
import os
import uuid

import streamlit as st

from agent import generate_travel_plan, refine_travel_plan
from destination_tips import MAX_PHOTO_BYTES, add_entry, get_entries, save_photo
from links import booking_hotels_link, google_flights_link
from memory_store import all_known_destinations, has_planned_trip, recall_all_trips

st.set_page_config(page_title="AI Travel Planning Agent", page_icon="✈️", layout="wide")

st.markdown(
"""
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Work+Sans:wght@400;500;600;700&family=Caveat:wght@500;600;700&display=swap" rel="stylesheet">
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
.dest-board { background-image: radial-gradient(rgba(20,33,61,.05) 1px, transparent 1px); background-size: 14px 14px; background-color: #F2ECE0; border-radius: 22px; padding: 1.8rem 1.6rem; margin-top: 0.6rem; }
.dest-grid { display:flex; flex-wrap:wrap; gap: 1.3rem; }
.dest-card { background:#fff; border-radius:12px; padding: 0.9rem 0.9rem 1.1rem 0.9rem; width: 206px; box-shadow: 0 16px 30px -18px rgba(20,33,61,.4); transform: rotate(-1.4deg); }
.dest-card:nth-child(3n+2) { transform: rotate(1.3deg); }
.dest-card:nth-child(3n) { transform: rotate(-0.6deg); }
.dest-card .cover { width:100%; aspect-ratio: 4/3; object-fit:cover; border-radius:6px; margin-bottom:0.7rem; background:#F2ECE0; display:block; }
.dest-card .name { font-family:'Fraunces',serif; font-weight:600; color:#14213D; font-size:1.02rem; line-height:1.2; }
.dest-card .count { font-family:'Caveat', cursive; font-size:1.35rem; color:#C2410C; margin-top:2px; }
.polaroid-wall { display:flex; flex-wrap:wrap; gap: 0.6rem 1.2rem; margin: 0.8rem 0 1.2rem 0; }
.polaroid { background:#fff; padding: 9px 9px 30px 9px; border-radius:2px; box-shadow: 0 12px 24px -14px rgba(20,33,61,.45); }
.polaroid.rot-l { transform: rotate(-3.2deg); }
.polaroid.rot-r { transform: rotate(2.6deg); }
.polaroid.rot-s { transform: rotate(-0.8deg); }
.polaroid img { width: 210px; height:210px; object-fit:cover; display:block; border-radius:1px; }
.polaroid .caption { font-family:'Caveat', cursive; font-size:1.2rem; color:#14213D; margin-top:7px; text-align:center; line-height:1.15; }
.memory-note { background:#FFFBF0; border:1px solid rgba(194,65,12,.16); border-radius:4px; padding:0.85rem 1.05rem; margin-bottom:0.7rem; box-shadow: 0 8px 18px -14px rgba(20,33,61,.3); }
.memory-note .meta { font-family:'Work Sans', sans-serif; font-size:0.68rem; color:#4A5568; text-transform:uppercase; letter-spacing:.06em; margin-bottom:5px; display:flex; gap:0.5rem; align-items:center; }
.memory-note .meta .verified { color:#0E7C6B; font-weight:700; }
.memory-note .text { font-family:'Caveat', cursive; font-size:1.3rem; line-height:1.3; color:#14213D; }
.locked-note { background:rgba(20,33,61,.05); border:1px dashed rgba(20,33,61,.22); border-radius:10px; padding:0.9rem 1.1rem; font-size:0.86rem; color:#4A5568; }
</style>
""",
    unsafe_allow_html=True,
)

if "started" not in st.session_state:
    st.session_state.started = False
if "show_my_trips" not in st.session_state:
    st.session_state.show_my_trips = False
if "show_destinations" not in st.session_state:
    st.session_state.show_destinations = False
if "selected_destination" not in st.session_state:
    st.session_state.selected_destination = None
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

nav_left, nav_plan, nav_trips, nav_dest, nav_account = st.columns([2, 2, 2, 2, 2])
with nav_plan:
    if st.button("✈️ Plan a trip", use_container_width=True):
        st.session_state.show_my_trips = False
        st.session_state.show_destinations = False
        st.rerun()
with nav_trips:
    if st.button("📖 My trips", use_container_width=True):
        st.session_state.show_my_trips = True
        st.session_state.show_destinations = False
        st.rerun()
with nav_dest:
    if st.button("🌍 Destinations", use_container_width=True):
        st.session_state.show_my_trips = False
        st.session_state.show_destinations = True
        st.session_state.selected_destination = None
        st.rerun()
with nav_account:
    if st.user.is_logged_in:
        if st.button(f"👤 {st.user.name or 'Account'}", use_container_width=True):
            st.logout()
    else:
        if st.button("Sign in", use_container_width=True):
            st.login()

needs_account = st.session_state.show_my_trips or st.session_state.started or st.session_state.show_destinations
if needs_account and not st.user.is_logged_in:
    st.markdown(
        '<p class="eyebrow">Sign in</p>'
        '<div class="page-head"><h1>Sign in to continue</h1>'
        '<p class="lede">An account means your trips are really saved to you — '
        "not to whoever opens this browser next — and that destination memories "
        "only come from travelers who actually planned that trip.</p></div>",
        unsafe_allow_html=True,
    )
    if st.button("Sign in with Google", type="primary"):
        st.login()
    st.stop()

user_id = st.user.email if st.user.is_logged_in else ""

if st.session_state.show_destinations:
    if st.session_state.selected_destination:
        destination = st.session_state.selected_destination
        back_col, _ = st.columns([2, 6])
        with back_col:
            if st.button("← All destinations", use_container_width=True):
                st.session_state.selected_destination = None
                st.rerun()
        st.markdown(
            f'<p class="eyebrow">Destination journal</p>'
            f'<div class="page-head"><h1>{html.escape(destination)}</h1>'
            '<p class="lede">Photos and stories from travelers who\'ve actually '
            "been here with this agent.</p></div>",
            unsafe_allow_html=True,
        )

        try:
            entries = get_entries(destination)
        except RuntimeError as exc:
            st.error(f"Could not load destination memories: {exc}")
            entries = []
        photo_entries = [e for e in entries if e.get("photo_url")]
        text_entries = [e for e in entries if e.get("text")]

        st.markdown('<div class="dest-board">', unsafe_allow_html=True)
        if photo_entries:
            st.markdown('<p class="section-label">📸 Photo wall</p>', unsafe_allow_html=True)
            rotations = ["rot-l", "rot-r", "rot-s"]
            tiles = []
            for i, entry in enumerate(photo_entries):
                caption = html.escape(entry["author"])
                photo_url = html.escape(entry["photo_url"])
                tiles.append(
                    f'<div class="polaroid {rotations[i % 3]}">'
                    f'<img src="{photo_url}" />'
                    f'<div class="caption">{caption}</div>'
                    "</div>"
                )
            st.markdown(f'<div class="polaroid-wall">{"".join(tiles)}</div>', unsafe_allow_html=True)

        st.markdown('<p class="section-label">💬 Stories</p>', unsafe_allow_html=True)
        if not text_entries:
            st.caption("No stories yet for this destination — be the first to share one.")
        for entry in text_entries:
            badge = ' <span class="verified">· ✓ Planned this trip</span>' if entry.get("verified") else ""
            st.markdown(
                '<div class="memory-note">'
                f'<div class="meta">{html.escape(entry["author"])}{badge}'
                f'<span>· {html.escape(entry["created_at"])}</span></div>'
                f'<div class="text">{html.escape(entry["text"])}</div>'
                "</div>",
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

        st.write("")
        if has_planned_trip(user_id, destination):
            st.markdown("#### Share a memory from your trip")
            with st.form("memory_form", clear_on_submit=True):
                memory_text = st.text_area("A story, a tip, whatever's worth passing on")
                memory_photo = st.file_uploader("A photo (optional)", type=["png", "jpg", "jpeg", "webp"])
                memory_submitted = st.form_submit_button("Share")
            if memory_submitted:
                if not memory_text.strip() and memory_photo is None:
                    st.warning("Add a photo, some text, or both before sharing.")
                elif memory_photo is not None and memory_photo.size > MAX_PHOTO_BYTES:
                    st.warning("That photo is too large — please keep it under 5 MB.")
                else:
                    try:
                        photo_url = ""
                        if memory_photo is not None:
                            suffix = os.path.splitext(memory_photo.name)[1] or ".jpg"
                            photo_url = save_photo(destination, memory_photo.getvalue(), suffix)
                        add_entry(destination, st.user.name or "A traveler", memory_text, verified=True, photo_url=photo_url)
                        st.success("Thanks — shared with everyone planning this destination.")
                        st.rerun()
                    except RuntimeError as exc:
                        st.error(f"Could not share this memory: {exc}")
        else:
            st.markdown(
                '<div class="locked-note">Plan a trip to '
                f"{html.escape(destination)} with this agent to unlock sharing a "
                "photo or story here.</div>",
                unsafe_allow_html=True,
            )
    else:
        st.markdown(
            '<p class="eyebrow">Community</p>'
            '<div class="page-head"><h1>Destinations</h1>'
            '<p class="lede">Every place travelers have actually planned here — '
            "pick one to see their photos and stories, or add your own.</p></div>",
            unsafe_allow_html=True,
        )
        try:
            destinations = all_known_destinations()
        except RuntimeError as exc:
            st.error(f"Could not load destinations: {exc}")
            destinations = []
        if not destinations:
            st.info("No destinations yet — plan a trip to add the first one.")
        else:
            st.markdown('<div class="dest-board"><div class="dest-grid">', unsafe_allow_html=True)
            cards_html = []
            cover_by_dest = {}
            for row in destinations:
                entries = get_entries(row["destination"])
                photo_entry = next((e for e in entries if e.get("photo_url")), None)
                cover_by_dest[row["destination"]] = photo_entry
            for row in destinations:
                dest = row["destination"]
                photo_entry = cover_by_dest.get(dest)
                if photo_entry:
                    cover_img = f'<img class="cover" src="{html.escape(photo_entry["photo_url"])}" />'
                else:
                    cover_img = '<div class="cover"></div>'
                plural = "trip" if row["trip_count"] == 1 else "trips"
                cards_html.append(
                    '<div class="dest-card">'
                    f"{cover_img}"
                    f'<div class="name">{html.escape(dest)}</div>'
                    f'<div class="count">{row["trip_count"]} {plural}</div>'
                    "</div>"
                )
            st.markdown("".join(cards_html), unsafe_allow_html=True)
            st.markdown("</div></div>", unsafe_allow_html=True)

            st.write("")
            pick_cols = st.columns(3)
            for i, row in enumerate(destinations):
                with pick_cols[i % 3]:
                    if st.button(f"Open {row['destination']}", key=f"open_{row['destination']}", use_container_width=True):
                        st.session_state.selected_destination = row["destination"]
                        st.rerun()
elif st.session_state.show_my_trips:
    st.markdown(
        '<p class="eyebrow">Your trips</p>'
        '<div class="page-head"><h1>Every trip you\'ve planned here</h1>'
        '<p class="lede">Saved to your account — sign in on any device to see '
        "them, not just this browser.</p></div>",
        unsafe_allow_html=True,
    )
    try:
        trips = recall_all_trips(user_id)
    except RuntimeError as exc:
        st.error(f"Could not load your trips: {exc}")
        trips = []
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
        st.markdown(f"### 🗺️ {st.session_state.destination} memories")
        st.caption(
            "Photos and stories from travelers who've actually been here — "
            "including, now, you."
        )
        if st.button(f"See memories for {st.session_state.destination} →", type="secondary"):
            st.session_state.show_destinations = True
            st.session_state.selected_destination = st.session_state.destination
            st.rerun()
