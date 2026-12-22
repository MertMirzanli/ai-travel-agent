import datetime
import html
import os
import uuid

import pydeck as pdk
import streamlit as st

from agent import generate_travel_plan, refine_travel_plan
from destination_tips import MAX_PHOTO_BYTES, add_entry, get_entries, save_photo
from i18n import format_date, option_label, translate
from links import booking_hotels_link, google_flights_link
from memory_store import all_known_destinations, delete_trip, has_planned_trip, recall_all_trips
from pdf_export import plan_to_pdf
from plan_view import day_label, localize_plan, return_date, split_plan

st.set_page_config(page_title="AI Travel Planning Agent", page_icon="✈️", layout="wide")

st.markdown(
"""
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,600;0,9..144,700;1,9..144,600&family=Work+Sans:wght@400;500;600;700&family=Caveat:wght@500;600;700&display=swap" rel="stylesheet">
<style>
:root {
  --ink: #3A2E25;
  --ink-soft: #7C6B5B;
  --paper: #FBF5E9;
  --paper-warm: #F1E3C8;
  --paper-card: #FFFDF7;
  --accent: #C2410C;
  --accent-soft: rgba(194,65,12,.14);
  --sage: #5B7553;
  --sage-soft: rgba(91,117,83,.16);
  --line: rgba(58,46,37,.16);
  --shadow: rgba(58,46,37,.28);
}
.block-container { padding-top: 4.4rem; max-width: 1040px; margin-left: auto; margin-right: auto; }
html, body, [class*="css"] { font-family: 'Work Sans', sans-serif; }
h1, h2, h3 { font-family: 'Fraunces', Georgia, serif; font-weight: 600; letter-spacing: -0.01em; color: var(--ink); }
hr { border-top: 2px dashed var(--line) !important; margin: 1.6rem 0 !important; }
table { border-radius: 10px; overflow: hidden; box-shadow: 0 10px 24px -12px var(--shadow); }
thead tr th { background-color: var(--ink) !important; color: var(--paper) !important; }
tbody tr:nth-child(even) { background-color: var(--paper-warm); }
.eyebrow { font-weight: 700; font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); display:flex; align-items:center; gap:6px; }
.eyebrow::before { content:'✦'; font-size:0.7rem; }
.brand { display:flex; align-items:center; height:100%; gap:0.45rem; padding-left:0.2rem; }
.brand .mark { font-size:1.5rem; display:inline-block; transform: rotate(-10deg); }
.brand .word { font-family:'Caveat', cursive; font-weight:700; font-size:1.5rem; color:var(--ink); line-height:1; white-space:nowrap; }
.hero-grid { display:flex; gap:2.5rem; align-items:center; padding: 1.5rem 0 1rem 0; flex-wrap: wrap; }
.hero-text { flex: 1.1; min-width: 300px; }
.hero-text h1 { font-size: 2.7rem; margin: 0.5rem 0 1rem 0; line-height: 1.12; }
.hero-text h1 em { font-style: normal; font-family:'Caveat', cursive; font-weight:700; color: var(--accent); }
.hero-text p.lede { font-size: 1.08rem; color: var(--ink-soft); max-width: 46ch; }
.hero-meta { display:flex; gap: 1.8rem; margin-top: 1.6rem; flex-wrap: wrap; }
.hero-meta div { font-size: 0.82rem; color: var(--ink-soft); }
.hero-meta strong { display:block; font-family: 'Fraunces', serif; font-size: 1.4rem; color:var(--ink); font-weight: 600; }
.preview-card { position:relative; flex: 0.9; min-width: 280px; background:var(--paper-card); border:1px solid var(--line); border-radius: 16px; padding: 1.3rem 1.3rem 1.1rem 1.3rem; box-shadow: 0 30px 60px -28px var(--shadow); transform: rotate(1deg); }
.preview-card::before { content:''; position:absolute; top:-13px; left:34px; width:64px; height:24px; background: rgba(194,65,12,.22); border:1px solid rgba(194,65,12,.3); transform: rotate(-4deg); border-radius:2px; }
.preview-top { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom: 0.8rem; }
.preview-top .dest { font-family:'Fraunces',serif; font-size:1.2rem; font-weight:600; color:var(--ink); }
.preview-top .route { font-size:0.78rem; color:var(--ink-soft); margin-top:2px; }
.good-pill { background: var(--sage-soft); color:var(--sage); border-radius:999px; padding:4px 11px; font-size:0.72rem; font-weight:600; white-space:nowrap; }
.mini-budget { width:100%; border-collapse:collapse; font-size:0.82rem; }
.mini-budget td { padding: 6px 2px; border-bottom:1px solid var(--line); color:var(--ink-soft); }
.mini-budget td:last-child { text-align:right; }
.mini-budget tr.total td { font-weight:700; color:var(--ink); border-bottom:none; }
.mini-chip-row { display:flex; gap:8px; margin-top:0.9rem; }
.mini-chip { flex:1; text-align:center; border:1px solid var(--line); border-radius:10px; padding:7px; font-size:0.78rem; font-weight:600; color:var(--ink); }
.steps-row { display:flex; gap:1.2rem; margin-top:0.5rem; flex-wrap: wrap; }
.step-card { flex:1; min-width:220px; background:var(--paper-card); border:1px solid var(--line); border-radius:16px; padding:1.3rem 1.2rem; box-shadow: 0 16px 32px -22px var(--shadow); }
.step-card .num { width:32px; height:32px; border-radius:50%; background:var(--paper-warm); display:flex; align-items:center; justify-content:center; font-family:'Caveat',cursive; font-weight:700; font-size:1.3rem; color:var(--accent); margin-bottom:0.8rem; transform: rotate(-6deg); }
.step-card h3 { font-size:1.02rem; margin:0; }
.step-card p { color:var(--ink-soft); font-size:0.88rem; margin-top:0.4rem; }
.page-head h1 { font-size: 2.1rem; margin: 0.4rem 0 0.5rem 0; }
.page-head p.lede { color:var(--ink-soft); font-size:1.02rem; max-width:60ch; margin:0; }
.section-label { font-weight:700; font-size:0.74rem; letter-spacing:0.08em; text-transform:uppercase; color:var(--accent); margin: 0.2rem 0 0.7rem 0; }
.trip-summary { display:flex; flex-wrap:wrap; background:var(--paper-card); border:1px solid var(--line); border-radius:16px; overflow:hidden; box-shadow: 0 20px 40px -26px var(--shadow); margin-bottom: 1.6rem; }
.trip-summary .cell { flex:1; min-width:150px; padding: 1.1rem 1.3rem; border-right:1px solid var(--line); }
.trip-summary .cell:last-child { border-right:none; }
.trip-summary .cell .k { font-size:0.7rem; text-transform:uppercase; letter-spacing:0.08em; color:var(--ink-soft); font-weight:600; }
.trip-summary .cell .v { font-family:'Fraunces',serif; font-size:1.12rem; color:var(--ink); font-weight:600; margin-top:3px; }
.trace-timeline { position:relative; padding-left: 1.6rem; margin-top: 0.4rem; }
.trace-step { position:relative; padding-bottom: 1.35rem; }
.trace-step:last-child { padding-bottom: 0; }
.trace-step::before { content:''; position:absolute; left:-1.35rem; top:0.3rem; width:9px; height:9px; border-radius:50%; background:var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.trace-step::after { content:''; position:absolute; left:-1.11rem; top:1rem; bottom:-0.25rem; width:1px; background:var(--line); }
.trace-step:last-child::after { display:none; }
.trace-head { display:flex; align-items:center; gap:0.6rem; flex-wrap:wrap; }
.trace-kind { font-size:0.62rem; text-transform:uppercase; letter-spacing:0.07em; font-weight:700; padding:2px 8px; border-radius:999px; }
.trace-kind.agent { background: var(--sage-soft); color:var(--sage); }
.trace-kind.tool { background: var(--accent-soft); color:var(--accent); }
.trace-title { font-weight:600; color:var(--ink); font-size:0.92rem; }
.trace-time { font-family: 'SFMono-Regular', Consolas, monospace; font-size:0.72rem; color:var(--ink-soft); background:var(--paper-warm); padding:1px 8px; border-radius:6px; margin-left:auto; }
.trace-detail { color:var(--ink-soft); font-size:0.8rem; margin-top:0.3rem; font-family: 'SFMono-Regular', Consolas, monospace; line-height:1.5; word-break: break-word; }
.trip-card-head { display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:0.4rem; }
.trip-card-head .dest { font-family:'Fraunces',serif; font-weight:600; font-size:1.08rem; color:var(--ink); }
.trip-card-head .date { font-size:0.76rem; color:var(--ink-soft); }
.dest-board { background-image: radial-gradient(var(--line) 1px, transparent 1px); background-size: 14px 14px; background-color: var(--paper-warm); border-radius: 22px; padding: 1.8rem 1.6rem; margin-top: 0.6rem; }
.dest-grid { display:flex; flex-wrap:wrap; gap: 1.3rem; }
.dest-card { position:relative; background:var(--paper-card); border-radius:12px; padding: 0.9rem 0.9rem 1.1rem 0.9rem; width: 206px; box-shadow: 0 16px 30px -18px var(--shadow); transform: rotate(-1.4deg); }
.dest-card::before { content:''; position:absolute; top:-9px; left:50%; margin-left:-24px; width:48px; height:17px; background: rgba(194,65,12,.22); border:1px solid rgba(194,65,12,.3); transform: rotate(-3deg); border-radius:2px; }
.dest-card:nth-child(3n+2) { transform: rotate(1.3deg); }
.dest-card:nth-child(3n+2)::before { transform: rotate(3deg); background: var(--sage-soft); border-color: rgba(91,117,83,.3); }
.dest-card:nth-child(3n) { transform: rotate(-0.6deg); }
.dest-card .cover { width:100%; aspect-ratio: 4/3; object-fit:cover; border-radius:6px; margin-bottom:0.7rem; background:var(--paper-warm); display:block; }
.dest-card .name { font-family:'Fraunces',serif; font-weight:600; color:var(--ink); font-size:1.02rem; line-height:1.2; }
.dest-card .count { font-family:'Caveat', cursive; font-size:1.35rem; color:var(--accent); margin-top:2px; }
.memory-grid { display:flex; flex-wrap:wrap; gap: 1.4rem; margin: 0.8rem 0 1.2rem 0; align-items:flex-start; }
.memory-card { background:#fff; padding: 10px 10px 14px 10px; border-radius:4px; box-shadow: 0 14px 26px -16px var(--shadow); width: 228px; }
.memory-card.rot-l { transform: rotate(-2.6deg); }
.memory-card.rot-r { transform: rotate(2.1deg); }
.memory-card.rot-s { transform: rotate(-0.7deg); }
.memory-card img { width: 100%; height:188px; object-fit:cover; display:block; border-radius:1px; margin-bottom: 10px; }
.memory-card .text { font-family:'Caveat', cursive; font-size:1.3rem; line-height:1.26; color:var(--ink); margin: 2px 2px 8px 2px; }
.memory-card .meta { font-family:'Work Sans', sans-serif; font-size:0.66rem; color:var(--ink-soft); text-transform:uppercase; letter-spacing:.05em; display:flex; gap:0.4rem; align-items:center; flex-wrap:wrap; padding: 0 2px; }
.memory-card .meta .verified { color:var(--sage); font-weight:700; }
.memory-card.text-only { background:#FFFBF0; border:1px solid rgba(194,65,12,.18); box-shadow: 0 8px 18px -14px var(--shadow); }
.locked-note { background: rgba(58,46,37,.05); border:1px dashed rgba(58,46,37,.26); border-radius:10px; padding:0.9rem 1.1rem; font-size:0.86rem; color:var(--ink-soft); }
.pin-card { position:relative; background: var(--sage-soft); border:1px solid rgba(91,117,83,.3); border-radius:14px; padding:0.9rem 1.3rem; margin: 1.6rem 0 0.9rem 0; transform: rotate(-0.4deg); }
.pin-card::before { content:'📌'; position:absolute; top:-11px; left:22px; font-size:1.2rem; transform: rotate(-12deg); }
.pin-card h4 { font-family:'Fraunces',serif; font-weight:600; color:var(--ink); margin:0 0 0.2rem 0; font-size:1.1rem; }
.pin-card p { color:var(--ink-soft); font-size:0.86rem; margin:0; }
div[data-testid="stForm"] { background: var(--paper-card); border:1.5px dashed rgba(194,65,12,.35); border-radius:16px; padding:1.3rem 1.4rem 0.3rem 1.4rem; }
</style>
""",
    unsafe_allow_html=True,
)

CURRENCIES = ["EUR", "USD", "TRY", "GBP"]
STYLES = ["Budget", "Balanced", "Luxury"]
INTERESTS = ["Food", "Culture", "Shopping", "Nature", "History", "Adventure", "Nightlife", "Art"]
DAY_COLORS = [[194, 65, 12], [91, 117, 83], [58, 46, 37], [176, 125, 43], [124, 72, 110], [46, 104, 122], [150, 60, 60]]

# Planning without an account spends the owner's Gemini quota, so it is capped.
GUEST_RUNS_PER_SESSION = 3
GUEST_RUNS_PER_DAY = 40

state = st.session_state
state.setdefault("page", "home")  # home | plan | trips | destinations
state.setdefault("lang", "tr" if (st.context.locale or "").lower().startswith("tr") else "en")
state.setdefault("selected_destination", None)
state.setdefault("trip", None)  # the open plan, in the same shape as a row of the trips table
state.setdefault("thread_id", str(uuid.uuid4()))
state.setdefault("guest_runs", 0)

user_id = st.user.email if st.user.is_logged_in else ""


def t(key: str, **values) -> str:
    return translate(state.lang, key, **values)


def caps(text: str) -> str:
    """Upper case for small labels. CSS would turn a Turkish "i" into "I"."""
    if state.lang == "tr":
        text = text.replace("i", "İ").replace("ı", "I")
    return html.escape(text.upper())


def markup(content: str) -> None:
    st.markdown(content, unsafe_allow_html=True)


def go(page: str) -> None:
    state.page = page
    state.selected_destination = None
    st.rerun()


def page_head(eyebrow: str, title: str, text: str = "") -> None:
    lede = f'<p class="lede">{html.escape(text)}</p>' if text else ""
    markup(f'<p class="eyebrow">{caps(eyebrow)}</p><div class="page-head"><h1>{html.escape(title)}</h1>{lede}</div>')


def money(amount: float, currency: str) -> str:
    number = f"{amount:,.0f}"
    return f"{number.replace(',', '.') if state.lang == 'tr' else number} {currency}"


@st.cache_resource
def guest_usage() -> dict:
    return {"day": None, "runs": 0}


def take_guest_run() -> bool:
    """Counts one agent run for a visitor without an account; False if over the cap."""
    usage = guest_usage()
    today = datetime.date.today()
    if usage["day"] != today:
        usage.update(day=today, runs=0)
    if state.guest_runs >= GUEST_RUNS_PER_SESSION or usage["runs"] >= GUEST_RUNS_PER_DAY:
        return False
    state.guest_runs += 1
    usage["runs"] += 1
    return True


@st.cache_data(show_spinner=False, max_entries=50)
def pdf_bytes(plan: str, language: str) -> bytes:
    return plan_to_pdf(localize_plan(plan, language))


def run_with_progress(run, error_key: str):
    """Runs the agent and lists each step on screen as it starts. Returns None on failure."""
    model_calls = 0
    with st.status(t("working"), expanded=True) as status:
        def on_event(kind: str, detail: str) -> None:
            nonlocal model_calls
            if kind == "model":
                model_calls += 1
                st.write("🧠 " + t("step_first" if model_calls == 1 else "step_next"))
            elif kind == "retry":
                st.write("🔁 " + t("step_retry", detail=detail))
            else:
                st.write("🔧 " + t(f"step_{detail}"))

        try:
            result = run(on_event)
        except Exception as exc:  # noqa: BLE001 - shown to the user, whatever went wrong
            status.update(label=t("failed"), state="error")
            st.error(t(error_key, error=exc))
            st.info(t("plan_failed_hint"))
            return None
        status.update(label=t("done"), state="complete")
    return result


def open_saved_trip(row: dict) -> None:
    """Loads a saved trip into the planner. Trips saved before the travelers,
    start_date, language and places columns existed have no value for them."""
    start = row.get("start_date")
    state.trip = {
        **row,
        "travelers": row.get("travelers") or 1,
        "language": row.get("language") or "en",
        "places": row.get("places") or [],
        "start_date": datetime.date.fromisoformat(start) if start else None,
        "saved": True,
    }
    state.thread_id = str(uuid.uuid4())
    state.agent_steps = []
    state.remembered_trips = []
    go("plan")


def navigation() -> None:
    brand, plan, trips, destinations, language, account = st.columns([2.5, 2, 1.8, 2, 1.7, 1.9])
    with brand:
        markup('<div class="brand"><span class="mark">🧭</span><span class="word">Travel Agent</span></div>')
    if plan.button(t("nav_plan"), use_container_width=True):
        go("plan")
    if trips.button(t("nav_trips"), use_container_width=True):
        go("trips")
    if destinations.button(t("nav_destinations"), use_container_width=True):
        go("destinations")
    if language.button(t("switch_language"), key="switch_language", use_container_width=True):
        state.lang = "en" if state.lang == "tr" else "tr"
        st.rerun()
    with account:
        if st.user.is_logged_in:
            with st.popover(f"👤 {st.user.name or t('account')}", use_container_width=True):
                st.caption(user_id)
                if st.button(t("sign_out"), use_container_width=True):
                    st.logout()
        elif st.button(t("sign_in"), key="nav_sign_in", use_container_width=True):
            st.login()


def sign_in_wall() -> None:
    page_head(t("sign_in"), t("wall_title"), t("wall_text"))
    if st.button(t("sign_in_google"), type="primary"):
        st.login()


def home_page() -> None:
    rows = "".join(
        f"<tr><td>{t(key)}</td><td>€{amount}</td></tr>"
        for key, amount in [("transport", 220), ("accommodation", 125), ("food", 150), ("attractions_other", 40)]
    )
    markup(
        f'<p class="eyebrow">{caps(t("home_eyebrow"))}</p><div class="hero-grid"><div class="hero-text">'
        f'<h1>{t("home_title")}</h1><p class="lede">{t("home_text")}</p><div class="hero-meta">'
        f'<div><strong>5</strong>{t("home_meta_budget")}</div>'
        f'<div><strong>2</strong>{t("home_meta_sources")}</div>'
        f'<div><strong>{t("home_meta_time_value")}</strong>{t("home_meta_time")}</div></div></div>'
        f'<div class="preview-card"><div class="preview-top"><div><div class="dest">{t("sample_place")}</div>'
        f'<div class="route">{t("sample_route")}</div></div><span class="good-pill">{t("sample_pill")}</span></div>'
        f'<table class="mini-budget">{rows}<tr class="total"><td>{t("sample_remaining")}</td><td>€65</td></tr></table>'
        f'<div class="mini-chip-row"><div class="mini-chip">{t("flights")}</div>'
        f'<div class="mini-chip">{t("hotels")}</div></div></div></div>'
    )
    _, center, _ = st.columns([1, 1, 1])
    if center.button(t("start"), type="primary", use_container_width=True):
        go("plan")
    cards = "".join(
        f'<div class="step-card"><div class="num">{n}</div><h3>{t(f"how_{n}_title")}</h3><p>{t(f"how_{n}_text")}</p></div>'
        for n in (1, 2, 3)
    )
    markup(
        f'<div style="margin-top:2.8rem;"><p class="eyebrow">{caps(t("how_eyebrow"))}</p>'
        f'<h2 style="margin:0.4rem 0 1.2rem 0; font-size:1.7rem;">{t("how_title")}</h2></div>'
        f'<div class="steps-row">{cards}</div>'
    )


def trips_page() -> None:
    page_head(t("trips_eyebrow"), t("trips_title"), t("trips_text"))
    try:
        trips = recall_all_trips(user_id)
    except Exception as exc:  # noqa: BLE001 - database or network failure
        st.error(t("trips_failed", error=exc))
        return
    if not trips:
        st.info(t("trips_empty"))
    for trip in trips:
        with st.container(border=True):
            created = datetime.date.fromisoformat(trip["created_at"][:10])
            markup(
                f'<div class="trip-card-head"><span class="dest">{html.escape(trip["destination"])}</span>'
                f'<span class="date">{format_date(state.lang, created)}</span></div>'
            )
            st.caption(t(
                "trip_line", origin=trip.get("origin") or "—", days=trip["days"],
                travelers=trip.get("travelers") or 1, budget=money(trip["budget"], trip["currency"]),
                style=option_label(state.lang, trip["travel_style"]),
            ))
            open_col, delete_col, _ = st.columns([2, 1.4, 4])
            if trip.get("plan") and open_col.button(
                t("trip_open"), key=f"open_{trip['id']}", type="primary", use_container_width=True
            ):
                open_saved_trip(trip)
            with delete_col.popover(t("trip_delete"), use_container_width=True):
                st.write(t("trip_delete_ask", place=trip["destination"]))
                if st.button(t("trip_delete_confirm"), key=f"delete_{trip['id']}"):
                    try:
                        delete_trip(user_id, trip["id"])
                    except Exception as exc:  # noqa: BLE001 - database or network failure
                        st.error(t("trip_delete_failed", error=exc))
                    else:
                        if state.trip and state.trip.get("id") == trip["id"]:
                            state.trip = None
                        st.toast(t("trip_deleted"))
                        st.rerun()


def destination_page(destination: str) -> None:
    back_col, _ = st.columns([2, 6])
    if back_col.button(t("dest_back"), use_container_width=True):
        go("destinations")
    page_head(t("journal_eyebrow"), destination, t("journal_text"))
    try:
        entries = get_entries(destination)
        may_share = has_planned_trip(user_id, destination)
    except Exception as exc:  # noqa: BLE001 - database or network failure
        st.error(t("journal_failed", error=exc))
        return

    markup(f'<p class="section-label">{caps(t("journal_section"))}</p>')
    if not entries:
        st.caption(t("journal_empty"))
    cards = []
    for i, entry in enumerate(entries):
        photo = f'<img src="{html.escape(entry["photo_url"])}" />' if entry.get("photo_url") else ""
        text = f'<div class="text">{html.escape(entry["text"])}</div>' if entry.get("text") else ""
        badge = f' <span class="verified">{caps(t("journal_badge"))}</span>' if entry.get("verified") else ""
        created = html.escape(entry.get("created_at", "")[:10])
        cards.append(
            f'<div class="memory-card {("rot-l", "rot-r", "rot-s")[i % 3]}{"" if photo else " text-only"}">{photo}{text}'
            f'<div class="meta">{caps(entry["author"])}{badge}<span>· {created}</span></div></div>'
        )
    if cards:
        markup(f'<div class="memory-grid">{"".join(cards)}</div>')

    if not may_share:
        markup(f'<div class="locked-note">{html.escape(t("share_locked", place=destination))}</div>')
        return
    markup(
        f'<div class="pin-card"><h4>{t("share_title")}</h4>'
        f'<p>{html.escape(t("share_text", place=destination))}</p></div>'
    )
    with st.form("memory_form", clear_on_submit=True):
        text = st.text_area(t("share_story"))
        photo = st.file_uploader(t("share_photo"), type=["png", "jpg", "jpeg", "webp"])
        submitted = st.form_submit_button(t("share_button"))
    if not submitted:
        return
    if not text.strip() and photo is None:
        st.warning(t("share_empty"))
    elif photo is not None and photo.size > MAX_PHOTO_BYTES:
        st.warning(t("share_large"))
    else:
        try:
            photo_url = ""
            if photo is not None:
                photo_url = save_photo(destination, photo.getvalue(), os.path.splitext(photo.name)[1] or ".jpg")
            add_entry(destination, st.user.name or t("a_traveler"), text, verified=True, photo_url=photo_url)
        except Exception as exc:  # noqa: BLE001 - database, storage or network failure
            st.error(t("share_failed", error=exc))
        else:
            st.toast(t("share_done"))
            st.rerun()


def destinations_page() -> None:
    page_head(t("dest_eyebrow"), t("dest_title"), t("dest_text"))
    try:
        destinations = all_known_destinations()
        covers = {
            row["destination"]: next((e["photo_url"] for e in get_entries(row["destination"]) if e.get("photo_url")), "")
            for row in destinations
        }
    except Exception as exc:  # noqa: BLE001 - database or network failure
        st.error(t("dest_failed", error=exc))
        return
    if not destinations:
        st.info(t("dest_empty"))
        return
    cards = []
    for row in destinations:
        cover = covers[row["destination"]]
        image = f'<img class="cover" src="{html.escape(cover)}" />' if cover else '<div class="cover"></div>'
        cards.append(
            f'<div class="dest-card">{image}<div class="name">{html.escape(row["destination"])}</div>'
            f'<div class="count">{t("dest_count", count=row["trip_count"])}</div></div>'
        )
    markup(f'<div class="dest-board"><div class="dest-grid">{"".join(cards)}</div></div>')
    st.write("")
    columns = st.columns(3)
    for i, row in enumerate(destinations):
        if columns[i % 3].button(
            t("dest_open", place=row["destination"]), key=f"open_{row['destination']}", use_container_width=True
        ):
            state.selected_destination = row["destination"]
            st.rerun()


def trip_form() -> None:
    """The planning form. Runs the agent on submit and opens the new plan."""
    with st.form("travel_form"):
        markup(f'<p class="section-label">{caps(t("route_dates"))}</p>')
        left, right = st.columns(2)
        origin = left.text_input(t("origin"), placeholder=t("origin_hint"), key="form_origin")
        destination = right.text_input(t("destination"), placeholder=t("destination_hint"), key="form_destination")
        left, middle, right = st.columns([2, 1, 1])
        start_date = left.date_input(
            t("departure"), value=datetime.date.today() + datetime.timedelta(days=30),
            min_value=datetime.date.today(), key="form_start",
        )
        days = middle.number_input(t("days"), min_value=1, max_value=30, value=5, key="form_days")
        travelers = right.number_input(t("travelers"), min_value=1, max_value=9, value=1, key="form_travelers")

        markup(f'<p class="section-label" style="margin-top:1.3rem;">{caps(t("budget_style"))}</p>')
        left, middle, right = st.columns([2, 1, 1])
        budget = left.number_input(t("budget"), min_value=1.0, value=600.0, step=50.0, key="form_budget")
        currency = middle.selectbox(t("currency"), CURRENCIES, key="form_currency")
        style = right.selectbox(
            t("style"), STYLES, format_func=lambda option: option_label(state.lang, option), key="form_style"
        )

        markup(f'<p class="section-label" style="margin-top:1.3rem;">{caps(t("interests"))}</p>')
        interests = st.multiselect(
            t("interests_label"), INTERESTS, default=["Food", "Culture", "Shopping"],
            format_func=lambda option: option_label(state.lang, option), key="form_interests",
        )
        submitted = st.form_submit_button(t("generate"), type="primary", use_container_width=True)

    if not submitted:
        return
    if not destination.strip():
        st.error(t("need_destination"))
        return
    if not origin.strip():
        st.error(t("need_origin"))
        return
    if not user_id and not take_guest_run():
        st.warning(t("guest_limit"))
        return

    trip = {
        "destination": destination.strip(), "origin": origin.strip(), "days": int(days), "budget": float(budget),
        "currency": currency, "interests": interests, "travel_style": style, "travelers": int(travelers),
        "start_date": start_date, "language": state.lang,
    }
    thread_id = str(uuid.uuid4())
    result = run_with_progress(
        lambda on_event: generate_travel_plan(**trip, thread_id=thread_id, user_id=user_id, on_event=on_event),
        "plan_failed",
    )
    if result is None:
        return
    state.thread_id = thread_id
    state.trip = {**trip, "id": result.trip_id, "plan": result.plan, "places": result.places or [], "saved": result.saved}
    state.agent_steps = result.steps
    state.remembered_trips = result.remembered_trips
    if result.saved and user_id:
        st.toast(t("saved"))
    st.rerun()


def places_map(places: list[dict]) -> None:
    points = [
        {**place, "label": str(place["day"]), "day_name": day_label(place["day"], state.lang),
         "color": DAY_COLORS[(place["day"] - 1) % len(DAY_COLORS)]}
        for place in places
    ]
    view = pdk.data_utils.compute_view([[p["lon"], p["lat"]] for p in points], view_proportion=1)
    view.zoom = min(view.zoom - 0.8, 13)  # leaves a margin so edge pins are not cut off
    st.pydeck_chart(pdk.Deck(
        map_style="light",
        initial_view_state=view,
        layers=[
            pdk.Layer("ScatterplotLayer", points, get_position="[lon, lat]", get_fill_color="color",
                      get_radius=1, radius_min_pixels=13, radius_max_pixels=13, pickable=True),
            pdk.Layer("TextLayer", points, get_position="[lon, lat]", get_text="label", get_size=14,
                      get_color=[255, 255, 255], font_weight=700),
        ],
        tooltip={"text": "{day_name}: {name}"},
    ), height=380)
    st.caption(t("map_note"))


def refine_section(trip: dict) -> None:
    st.markdown(f"#### {t('refine_title')}")
    st.caption(t("refine_note"))
    with st.form("refine_form", clear_on_submit=True):
        request = st.text_input(t("refine_title"), placeholder=t("refine_hint"), label_visibility="collapsed")
        submitted = st.form_submit_button(t("refine_button"))
    if not submitted:
        return
    if not request.strip():
        st.warning(t("refine_empty"))
        return
    if not user_id and not take_guest_run():
        st.warning(t("guest_limit"))
        return
    result = run_with_progress(
        lambda on_event: refine_travel_plan(
            state.thread_id, request.strip(), trip, user_id=user_id, language=trip["language"], on_event=on_event
        ),
        "refine_failed",
    )
    if result is None:
        return
    trip["plan"], trip["saved"] = result.plan, result.saved
    trip["days"] = result.days or trip["days"]
    if result.places is not None:
        trip["places"] = result.places
    state.agent_steps = result.steps
    if result.saved and user_id:
        st.toast(t("saved"))
    st.rerun()


def trace_section(steps: list[dict]) -> None:
    with st.expander(t("trace_title")):
        st.caption(t("trace_note"))
        rows = []
        for step in steps:
            kind = html.escape(step["node"])
            rows.append(
                f'<div class="trace-step"><div class="trace-head"><span class="trace-kind {kind}">{kind}</span>'
                f'<span class="trace-title">{html.escape(step["title"])}</span>'
                f'<span class="trace-time">{step["elapsed_s"]}s</span></div>'
                f'<div class="trace-detail">{html.escape(step["detail"])}</div></div>'
            )
        markup(f'<div class="trace-timeline">{"".join(rows)}</div>')


def booking_section(trip: dict) -> None:
    start, end = trip["start_date"], return_date(trip["start_date"], trip["days"])
    st.markdown(f"### {t('book_title')}")
    with st.container(border=True):
        st.caption(t("book_note"))
        left, right = st.columns(2)
        left.link_button(
            t("book_flights"),
            google_flights_link(trip["origin"], trip["destination"], start, end, trip["travelers"]),
            use_container_width=True,
        )
        if end > start:  # a day trip needs no hotel
            right.link_button(
                t("book_hotels"), booking_hotels_link(trip["destination"], start, end, trip["travelers"]),
                use_container_width=True,
            )


def plan_section(trip: dict) -> None:
    if not user_id:
        st.warning(t("guest_not_saved"))
    elif not trip["saved"]:
        st.warning(t("not_saved"))

    cells = [(t("route"), f'{trip["origin"] or "—"} → {trip["destination"]}')]
    if trip["start_date"]:
        end = return_date(trip["start_date"], trip["days"])
        cells.append((t("dates"), f'{format_date(state.lang, trip["start_date"])} – {format_date(state.lang, end)}'))
    cells += [
        (t("duration"), t("duration_value", days=trip["days"], nights=trip["days"] - 1)),
        (t("travelers_short"), str(trip["travelers"])),
        (t("budget_short"), money(trip["budget"], trip["currency"])),
    ]
    markup('<div class="trip-summary">' + "".join(
        f'<div class="cell"><div class="k">{caps(key)}</div><div class="v">{html.escape(value)}</div></div>'
        for key, value in cells
    ) + "</div>")
    if state.get("remembered_trips"):
        st.caption(t("memory_note", places=", ".join(row["destination"] for row in state.remembered_trips)))

    parts = split_plan(trip["plan"])
    if parts.overview:
        st.markdown(parts.overview)
    if trip["places"]:
        st.markdown(f"### {t('map_title')}")
        places_map(trip["places"])
    if parts.days:
        st.markdown(f"### {t('days_title')}")
        for tab, (_, title, body) in zip(st.tabs([day_label(day[0], state.lang) for day in parts.days]), parts.days):
            with tab:
                if title:
                    st.markdown(f"#### {title}")
                st.markdown(body)
    st.warning(t("estimate_note"), icon="💶")
    if parts.extras:
        st.markdown(parts.extras)

    st.download_button(
        t("download_pdf"), data=pdf_bytes(trip["plan"], trip["language"]),
        file_name="travel_plan.pdf", mime="application/pdf",
    )
    refine_section(trip)
    if state.get("agent_steps"):
        trace_section(state.agent_steps)
    if trip["start_date"]:
        st.divider()
        booking_section(trip)
    if user_id and st.button(t("see_memories", place=trip["destination"])):
        state.page = "destinations"
        state.selected_destination = trip["destination"]
        st.rerun()


def plan_page() -> None:
    header_col, back_col = st.columns([5, 1])
    with header_col:
        page_head(t("plan_eyebrow"), t("plan_title"))
    if back_col.button(t("back"), use_container_width=True):
        go("home")
    if not user_id and not state.trip:
        st.info(t("guest_note"))
    with st.expander(t("new_trip"), expanded=state.trip is None):
        trip_form()
    if state.trip:
        plan_section(state.trip)


navigation()
if state.page == "home":
    home_page()
elif state.page == "plan":
    plan_page()
elif not user_id:
    sign_in_wall()
elif state.page == "trips":
    trips_page()
elif state.selected_destination:
    destination_page(state.selected_destination)
else:
    destinations_page()
