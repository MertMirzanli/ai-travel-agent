import datetime
import html
import json
import logging
import os
import re
import time
import uuid
from pathlib import Path
from urllib.parse import urlencode

import pydeck as pdk
import requests
import streamlit as st

import agent_log
from agent import UnknownDestination, generate_travel_plan, refine_travel_plan, save_conversation
from calendar_export import plan_to_ics
from cities import city_suggestions
from destination_tips import MAX_PHOTO_BYTES, add_entry, get_entries, save_photo
from i18n import format_date, format_day, format_range, in_month, option_label, translate
from links import booking_hotels_link, google_flights_link, map_link
from mcp_server import WIKIPEDIA_HEADERS, get_climate_normals
from memory_store import (
    GUEST, all_known_destinations, claim_trips, delete_trip, get_trip, has_planned_trip, recall_all_trips, remember_trip,
)
from opinions import (
    DATES, MAX_COMMENT, MAX_NAME, TooManyOpinions, change_request, date_votes, delete_opinion, get_opinions,
    mark_applied, needs_update, save_opinion, tally, waiting_counts,
)
from pdf_export import plan_to_pdf
from photos import article_intros, article_photos, city_photos, english_titles
from plan_view import (
    Budget, day_label, day_slots, localize_plan, read_budget, return_date, split_plan, split_sections, split_title,
)
from sharing import read_share_token, share_token
from sight_facts import FORECAST_DAYS, get_route_duration, get_weather_forecast, hours_on, sight_facts
from trip_book import book_pages
from venues import plain

logger = logging.getLogger(__name__)

HERE = Path(__file__).parent

st.set_page_config(page_title="AI Travel Planning Agent", page_icon=":material/travel_explore:", layout="wide")
st.html(HERE / "style.css")
st.html(HERE / "agent_log.css")

CURRENCIES = ["EUR", "USD", "TRY", "GBP"]
STYLES = ["Budget", "Balanced", "Luxury"]
INTERESTS = ["Food", "Culture", "Shopping", "Nature", "History", "Adventure", "Nightlife", "Art"]
BAR_COLORS = ["#17392F", "#3F7462", "#B93C14", "#8A978F", "#D9A441"]
IDEAS = [("tokyo", "Tokyo", "Tokyo"), ("vienna", "Vienna", "Viyana"), ("rome", "Rome", "Roma")]  # file, en, tr

# Planning without an account spends the owner's Gemini quota, so it is capped.
GUEST_RUNS_PER_SESSION = 3
GUEST_RUNS_PER_DAY = 40

# The open plan is also kept here for a day, so that signing in or reloading the
# page does not lose it. The browser remembers which one is its own. That goes
# through a component because Streamlit Cloud does not pass our cookies on.
browser_memory = st.components.v2.component("browser_memory", js="""
export default function ({ data, setStateValue, parentElement }) {
  // Streamlit says every page is in English, so Chrome would translate the Turkish one into broken Turkish.
  document.documentElement.lang = data.language;
  document.documentElement.translate = false;
  if (!document.querySelector('meta[name="google"]')) {
    document.head.append(Object.assign(document.createElement("meta"), { name: "google", content: "notranslate" }));
  }
  try {
    if (data.visitor) { // its own id: for changing an opinion later, and for owning a plan without an account
      const known = localStorage.getItem("travel_visitor");
      if (!known) localStorage.setItem("travel_visitor", data.visitor);
      else if (known !== data.visitor) setStateValue("visitor", known);
    }
    if (data.draft) {
      localStorage.setItem("travel_draft", data.draft);
    } else if (!parentElement.asked) {
      parentElement.asked = true;
      const draft = localStorage.getItem("travel_draft");
      if (draft) setStateValue("draft", draft);
    }
  } catch (error) { /* storage is blocked: the plan just won't survive a reload */ }
}
""")
DRAFT_SECONDS = 24 * 3600
MAX_DRAFTS = 300

city_picker = st.components.v2.component("city_picker", js=(HERE / "city_picker.js").read_text(encoding="utf-8"))
trip_book = st.components.v2.component(
    "trip_book", js=(HERE / "trip_book.js").read_text(encoding="utf-8"),
    css=(HERE / "trip_book.css").read_text(encoding="utf-8"), isolate_styles=False,
)
BOOK_LABELS = ("title", "teaser", "open", "close", "play", "pause", "back", "next", "cover", "end", "stops",
               "next_stop", "distance", "next_day", "to_end", "source", "no_map")

state = st.session_state
state.setdefault("page", "home")  # home (the planning form) | plan (the open plan) | trips | destinations
state.setdefault("lang", "tr" if (st.context.locale or "").lower().startswith("tr") else "en")
state.setdefault("selected_destination", None)
state.setdefault("trip", None)  # the open plan, in the same shape as a row of the trips table
state.setdefault("thread_id", str(uuid.uuid4()))
state.setdefault("guest_runs", 0)
state.setdefault("visitor", uuid.uuid4().hex)  # replaced by the id the browser remembers, if it has one

user_id = st.user.email if st.user.get("is_logged_in") else ""  # missing when sign-in is not configured


def owner_id() -> str:
    """Whose trips these are. Without an account they belong to the browser. Only that
    browser knows the id, so it must never be shown on a page."""
    return user_id or GUEST + state.visitor


def t(key: str, **values) -> str:
    return translate(state.lang, key, **values)


def md(text: str) -> str:
    """Plan text for use inside our HTML: keeps its Markdown, but no HTML, and
    keeps "$50 ... $30" from being read as a formula."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace("$", "\\$")


def markup(content: str) -> None:
    st.markdown(content, unsafe_allow_html=True)


def show_error(key: str, exc: Exception) -> None:
    logger.error("%s: %s", key, exc)
    st.error(t(key))


def go(page: str, destination: str | None = None, filled: dict | None = None) -> None:
    state.filled = filled
    state.link_failed = False
    state.page = page
    state.selected_destination = destination
    state.scroll_top = True
    if page != "plan" and state.trip and state.trip.get("shared"):
        state.trip = None
        st.query_params.clear()
    draft = drafts().get(state.get("draft"))
    if draft:
        draft["open"] = page == "plan"
    st.rerun()


@st.cache_resource
def drafts() -> dict:
    return {}


def keep_draft() -> None:
    """Remembers the open plan for this browser."""
    kept = drafts()
    state.draft = state.get("draft") or uuid.uuid4().hex
    kept.pop(state.draft, None)
    while len(kept) >= MAX_DRAFTS:
        kept.pop(next(iter(kept)))
    kept[state.draft] = {
        "trip": dict(state.trip), "thread_id": state.thread_id, "steps": state.agent_steps,
        "owner": user_id, "at": time.time(), "open": True,
    }


def load_draft(draft: dict) -> None:
    state.trip, state.thread_id = dict(draft["trip"]), draft["thread_id"]
    state.agent_steps, state.remembered_trips = draft["steps"], []


def store_trip(trip: dict) -> None:
    owner = owner_id()
    trip["id"] = remember_trip(
        owner, trip["destination"], trip["origin"], trip["days"], trip["budget"], trip["currency"],
        trip["interests"], trip["travel_style"], trip["plan"], trip["travelers"],
        trip["start_date"].isoformat() if trip["start_date"] else None, trip["language"], trip["places"],
    )
    trip["user_id"], trip["saved"] = owner, True
    save_conversation(state.thread_id, trip["id"])


def restore_draft(token: str) -> None:
    """Brings back the plan after a reload. A plan made without an account is
    saved to the account the visitor has just signed in to."""
    draft = drafts().get(token)
    if not draft or time.time() - draft["at"] > DRAFT_SECONDS or draft["owner"] not in ("", user_id):
        return
    state.draft = token
    adopt = user_id and not draft["owner"]
    if adopt:
        trip = draft["trip"]
        draft["owner"] = user_id  # first, so that a second tab does not save it again
        try:
            if trip.get("id"):  # already stored, because it was shared
                claim_trips(trip["user_id"], user_id)
                trip["user_id"] = user_id
            else:
                store_trip(trip)
                st.toast(t("saved"))
        except Exception as exc:  # noqa: BLE001 - database or network failure
            logger.error("Could not save the plan after sign-in: %s", exc)
            draft["owner"] = ""
            trip["saved"] = False
    if not state.trip:  # nothing else was opened in the meantime
        load_draft(draft)
        if draft["open"] or adopt:
            state.page = "plan"


def forget_draft() -> None:
    drafts().pop(state.get("draft"), None)


def open_shared(token: str) -> None:
    """Opens the plan of a share link: read-only, unless it is the visitor's own."""
    try:
        trip_id = read_share_token(token)
        row = get_trip(trip_id, owner_id()) if trip_id else None
    except Exception as exc:  # noqa: BLE001 - database or network failure
        logger.error("Could not open a shared plan: %s", exc)
        row = None
    if not row or not row.get("plan"):
        st.query_params.clear()
        state.link_failed = True
        return
    state.agent_steps, state.remembered_trips = [], []
    state.page = "plan"
    if row["mine"]:
        st.query_params.clear()
        state.trip = {**trip_from_row(row), "user_id": owner_id()}
        state.thread_id = str(uuid.uuid4())
        keep_draft()
    else:
        state.trip = {**trip_from_row(row), "id": None, "shared": trip_id}


def visitor_known() -> None:
    """The browser has told us its id: what was made with it is this visitor's."""
    if user_id:
        try:
            if claim_trips(GUEST + state.visitor, user_id):
                st.toast(t("saved"))
        except Exception as exc:  # noqa: BLE001 - they stay with the browser and are moved next time
            logger.error("Could not move the trips to the account: %s", exc)
    if state.trip and state.trip.get("shared") and st.query_params.get("plan"):
        open_shared(st.query_params["plan"])
        st.rerun()


def share_link(trip_id: str) -> str:
    address = re.split(r"/~/|[?#]", st.context.url or "")[0].rstrip("/")
    return f"{address}/?plan={share_token(trip_id)}"


def page_effects() -> None:
    """The two things Streamlit cannot do itself: scroll up when another page
    opens, and let the browser remember its open plan."""
    with st.container(key="effects"):
        memory = browser_memory(
            key="browser_memory", data={"draft": state.get("draft"), "visitor": state.visitor, "language": state.lang},
            on_draft_change=lambda: None, on_visitor_change=lambda: None,
        )
        remembered = memory.draft
        if state.pop("scroll_top", False):  # the random part makes the browser run it every time
            st.html(
                f"<script>/* {uuid.uuid4().hex} */"
                "document.querySelector('[data-testid=\"stMain\"]')?.scrollTo(0, 0);</script>",
                unsafe_allow_javascript=True,
            )
    if re.fullmatch(r"[0-9a-f]{32}", memory.visitor or "") and memory.visitor != state.visitor:
        state.visitor = memory.visitor
        visitor_known()
    if remembered and "asked_draft" not in state:
        state.asked_draft = True
        if not state.get("draft"):
            restore_draft(remembered)
            if state.get("draft"):
                state.scroll_top = True
                st.rerun()


def page_head(title: str, text: str = "") -> None:
    lede = f'<p class="lede">{html.escape(text)}</p>' if text else ""
    markup(f'<div class="page-head"><h1>{html.escape(title)}</h1>{lede}</div>')


def travelers_text(count: int) -> str:
    return t("traveler_one") if count == 1 else t("traveler_count", count=count)


def short_name(destination: str) -> str:
    return destination.split(",")[0].strip() or destination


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


def return_guest_run() -> None:
    """A run that produced no plan does not count for the visitor."""
    if not user_id:
        state.guest_runs -= 1


@st.cache_data(show_spinner=False, max_entries=50)
def ics_bytes(plan: str, destination: str, start: datetime.date, language: str) -> bytes:
    return plan_to_ics(plan, destination, start, language)


@st.cache_data(show_spinner=False, max_entries=50)
def pdf_bytes(plan: str, language: str) -> bytes:
    return plan_to_pdf(localize_plan(plan, language))


# Photos and weather are extras: when a lookup fails the page is drawn without
# them and tries again after a minute. Successful lookups are kept for a day.
@st.cache_data(show_spinner=False, ttl=86400, max_entries=500)
def _cached_lookup(kind: str, key: tuple) -> dict:
    if kind == "cities":
        return city_photos(list(key))
    if kind == "sights":
        return article_photos(list(key))
    if kind == "intros":
        language, *titles = key
        return article_intros(titles, language)
    if kind == "facts":
        return sight_facts([dict(zip(("day", "name", "lat", "lon"), place)) for place in key], WIKIPEDIA_HEADERS)
    if kind == "ways":
        return get_route_duration([dict(zip(("day", "name", "lat", "lon"), place)) for place in key], WIKIPEDIA_HEADERS)
    if kind == "forecast":
        return get_weather_forecast(*key[1:])
    destination, month = key
    city = lookup("cities", (destination,)).get(destination)  # already looked up for the cover photo
    weather = get_climate_normals(city["name"] if city else english_titles([destination])[destination], month)
    if "error" in weather:
        raise ValueError(weather["error"])
    return weather


@st.cache_data(show_spinner=False, ttl=60, max_entries=500)
def lookup(kind: str, key: tuple) -> dict:
    try:
        return _cached_lookup(kind, key) if key else {}
    except (requests.RequestException, KeyError, ValueError):
        return {}


@st.cache_data(show_spinner=False)
def sample_trips() -> dict:
    return json.loads((HERE / "sample_trip.json").read_text(encoding="utf-8"))


def open_sample() -> None:
    state.trip = {
        **sample_trips()[state.lang], "sample": True, "saved": True, "id": None, "language": state.lang,
        "destination": "Tokyo, Japonya" if state.lang == "tr" else "Tokyo, Japan",
        "origin": "İstanbul" if state.lang == "tr" else "Istanbul", "days": 5, "travelers": 1,
        "budget": 2000, "currency": "EUR", "start_date": datetime.date(2027, 4, 14),
    }
    state.agent_steps, state.remembered_trips = [], []


def footer(photos: list[dict]) -> None:
    """Credits for the photos on the page, which their licenses ask for."""
    credits = {photo["source"]: photo for photo in photos}
    links = ", ".join(
        f'<a href="{html.escape(photo["source"])}" target="_blank">{html.escape(photo["author"])}</a>'
        + (f' ({html.escape(photo["license"])})' if photo["license"] else "")
        for photo in credits.values()
    )
    markup(f'<div class="foot">{t("photo_credits")}: {links}</div>' if links else '<div class="foot"></div>')


@st.cache_data(show_spinner=False)
def bundled_credits() -> list[dict]:
    rows = [line.strip("| \n").split(" | ") for line in (HERE / "static/CREDITS.md").open(encoding="utf-8")
            if ".jpg |" in line]
    return [{"author": author, "license": licence, "source": source} for _, author, licence, source in rows]


def run_with_progress(run, error_key: str):
    """Runs the agent and lists each step on screen as it starts. Returns None on failure."""
    model_calls = 0
    with st.status(t("working"), expanded=True) as status:
        def on_event(kind: str, detail: str) -> None:
            nonlocal model_calls
            if kind == "model":
                model_calls += 1
                st.write(t("step_first" if model_calls == 1 else "step_next"))
            elif kind == "retry":
                st.write(t("step_retry", detail=detail))
            else:
                st.write(t(f"step_{detail}"))

        try:
            result = run(on_event)
        except UnknownDestination as exc:
            status.update(label=t("failed"), state="error", expanded=True)
            st.error(t("unknown_destination", place=exc))
            return_guest_run()
            return None
        except Exception as exc:  # noqa: BLE001 - whatever went wrong, the visitor gets an answer
            status.update(label=t("failed"), state="error", expanded=True)
            show_error(error_key, exc)
            st.write(t("plan_failed_hint"))
            return_guest_run()
            return None
        status.update(label=t("done"), state="complete")
    return result


def trip_from_row(row: dict) -> dict:
    """A saved trip in the shape the plan page uses. Trips saved before the travelers,
    start_date, language and places columns existed have no value for them."""
    start = row.get("start_date")
    return {
        **row,
        "travelers": row.get("travelers") or 1,
        "language": row.get("language") or "en",
        "places": row.get("places") or [],
        "start_date": datetime.date.fromisoformat(start) if start else None,
        "saved": True,
    }


def open_saved_trip(row: dict) -> None:
    state.trip = trip_from_row(row)
    state.thread_id = str(uuid.uuid4())
    state.agent_steps = []
    state.remembered_trips = []
    keep_draft()
    go("plan")


def navigation() -> None:
    page = "home" if state.page == "plan" and not (state.trip and state.trip.get("id")) else state.page
    active = {"home": "nav_plan", "destinations": "nav_destinations"}.get(page, "nav_trips")
    st.html(f"<style>.st-key-{active} button {{ border-bottom-color: var(--green) !important; }}</style>")
    with st.container(key="nav", horizontal=True, vertical_alignment="center"):
        if st.button("Travel Agent", key="brand", type="tertiary"):
            go("home")
        with st.container(key="nav_links", horizontal=True):
            for key, target in (("nav_plan", "home"), ("nav_destinations", "destinations"), ("nav_trips", "trips")):
                if st.button(t(key), key=key, type="tertiary"):
                    go(target)
        with st.container(key="nav_account", horizontal=True, vertical_alignment="center"):
            if st.button(t("switch_language"), key="switch_language", type="tertiary"):
                state.lang = "en" if state.lang == "tr" else "tr"
                if state.trip and state.trip.get("sample"):
                    open_sample()
                st.rerun()
            if user_id:
                with st.popover(t("account")):
                    st.write(st.user.name or "")
                    st.caption(user_id)
                    if st.button(t("sign_out"), use_container_width=True):
                        forget_draft()
                        st.logout()
            elif st.button(t("sign_in"), key="nav_sign_in"):
                st.login()


def sign_in_wall() -> None:
    page_head(t(f"wall_{state.page}_title"), t(f"wall_{state.page}_text"))
    if st.button(t("sign_in_google"), type="primary"):
        st.login()


def pick_idea(place: str) -> None:
    state.form_destination = place
    state.scroll_top = True
    st.toast(t("idea_picked", place=place))


def home_page() -> None:
    with st.container(key="hero"):
        markup(f'<h1>{t("home_title")}</h1><p class="hero-text">{t("home_text")}</p>')
        trip_form()
        draft = drafts().get(state.get("draft"))
        if draft and st.button(
            t("open_plan", place=short_name(draft["trip"]["destination"])), key="back_to_plan", type="tertiary"
        ):
            load_draft(draft)
            go("plan")

    with st.container(key="sample"):
        text, pictures = st.columns([1, 1.25], gap="large", vertical_alignment="center")
        with text:
            markup(f'<h2>{t("sample_title")}</h2><p class="lede">{t("sample_text")}</p>')
            sections = split_sections(split_plan(sample_trips()[state.lang]["plan"]).extras)
            budget = next(filter(None, (read_budget(body) for _, body in sections)))
            markup('<div class="costs">' + "".join(
                f"<div><span>{html.escape(name)}</span><b>{money(amount, '€')}</b></div>" for name, _, amount in budget.items
            ) + "</div>")
            if st.button(t("sample_open"), key="open_sample", type="primary"):
                open_sample()
                go("plan")
        with pictures:
            markup('<div class="mosaic"><img src="app/static/sensoji.jpg" alt="Senso-ji">'
                   '<img src="app/static/shibuya.jpg" alt="Shibuya Crossing">'
                   '<img src="app/static/gyoen.jpg" alt="Shinjuku Gyoen"></div>')

    markup('<div class="steps">' + "".join(
        f'<div><h3>{t(f"how_{n}_title")}</h3><p>{t(f"how_{n}_text")}</p></div>' for n in (1, 2, 3)
    ) + "</div>")

    with st.container(key="ideas"):
        markup(f'<h2>{t("ideas_title")}</h2>')
        for column, (file, english, turkish) in zip(st.columns(3, gap="medium"), IDEAS):
            place = turkish if state.lang == "tr" else english
            with column:
                markup(f'<img class="cover" src="app/static/{file}.jpg" alt=""><p class="place" style="margin-top:.8rem">{place}</p>')
                st.button(t("idea_pick", place=place), key=f"idea_{file}", on_click=pick_idea, args=(place,))
    footer(bundled_credits())


def cover(photo_url: str, name: str) -> str:
    if photo_url:
        return f'<img class="cover" src="{html.escape(photo_url)}" alt="">'
    return f'<div class="cover blank">{html.escape(name)}</div>'


def trips_page() -> None:
    try:
        trips = recall_all_trips(owner_id())
    except Exception as exc:  # noqa: BLE001 - database or network failure
        show_error("trips_failed", exc)
        return
    if not (user_id or trips):
        sign_in_wall()
        return
    page_head(t("trips_title"), t("trips_text" if user_id else "trips_text_guest"))
    if not user_id and st.button(t("sign_in_save"), key="trips_sign_in"):
        st.login()
    if not trips:
        st.info(t("trips_empty"))
    photos = lookup("cities", tuple(sorted({trip["destination"] for trip in trips})[:50]))
    try:
        waiting = waiting_counts([trip["id"] for trip in trips])
    except Exception as exc:  # noqa: BLE001 - the list is useful without them
        logger.warning("Could not count the opinions: %s", exc)
        waiting = {}
    for trip in trips:
        with st.container(border=True):
            picture, details = st.columns([1, 2.6], gap="medium", vertical_alignment="center")
        photo = photos.get(trip["destination"], {})
        with picture:
            markup(f'<div class="trip">{cover(photo.get("url", ""), short_name(trip["destination"]))}</div>')
        with details:
            created = datetime.date.fromisoformat(trip["created_at"][:10])
            markup(f'<p class="place">{html.escape(trip["destination"])}</p>')
            st.caption(t(
                "trip_line", origin=trip.get("origin") or "—", days=trip["days"],
                travelers=travelers_text(trip.get("travelers") or 1), budget=money(trip["budget"], trip["currency"]),
                style=option_label(state.lang, trip["travel_style"]),
            ) + f" · {format_date(state.lang, created)}")
            if count := waiting.get(trip["id"]):
                markup(f'<p class="waiting">{t("friends_waiting_one") if count == 1 else t("friends_waiting", count=count)}</p>')
            open_col, delete_col, _ = st.columns([2, 1.4, 4])
            if trip.get("plan") and open_col.button(
                t("trip_open"), key=f"open_{trip['id']}", type="primary", use_container_width=True
            ):
                open_saved_trip(trip)
            with delete_col.popover(t("trip_delete"), use_container_width=True):
                st.write(t("trip_delete_ask", place=trip["destination"]))
                if st.button(t("trip_delete_confirm"), key=f"delete_{trip['id']}"):
                    try:
                        delete_trip(owner_id(), trip["id"])
                    except Exception as exc:  # noqa: BLE001 - database or network failure
                        show_error("trip_delete_failed", exc)
                    else:
                        if state.trip and state.trip.get("id") == trip["id"]:
                            state.trip = None
                            forget_draft()
                        st.toast(t("trip_deleted"))
                        st.rerun()
    footer(list(photos.values()))


def destination_page(destination: str) -> None:
    back_col, _ = st.columns([2, 6])
    if back_col.button(t("dest_back"), use_container_width=True):
        go("destinations")
    page_head(destination, t("journal_text"))
    try:
        entries = get_entries(destination)
        may_share = has_planned_trip(user_id, destination)
    except Exception as exc:  # noqa: BLE001 - database or network failure
        show_error("journal_failed", exc)
        return

    markup(f'<h2>{t("journal_section")}</h2>')
    if not entries:
        st.caption(t("journal_empty"))
    cards = []
    for entry in entries:
        photo = f'<img src="{html.escape(entry["photo_url"])}" alt="">' if entry.get("photo_url") else ""
        text = html.escape(entry["text"]).replace("\n", "<br>").replace("$", "&#36;") if entry.get("text") else ""
        badge = f' {t("journal_badge")}' if entry.get("verified") else ""
        cards.append(
            f'<div class="memory">{photo}<div>{text}<p class="note">{html.escape(entry["author"])}{badge}'
            f' · {html.escape(entry.get("created_at", "")[:10])}</p></div></div>'
        )
    if cards:
        markup(f'<div class="memories">{"".join(cards)}</div>')

    if not may_share:
        markup(f'<div class="locked">{html.escape(t("share_locked", place=destination))}</div>')
        return
    markup(f'<h2 style="margin-top:1.5rem">{t("share_title")}</h2>'
           f'<p class="lede">{html.escape(t("share_text", place=destination))}</p>')
    with st.form("memory_form", clear_on_submit=True):
        text = st.text_area(t("share_story"))
        photo = st.file_uploader(t("share_photo"), type=["png", "jpg", "jpeg", "webp"])
        submitted = st.form_submit_button(t("share_button"), type="primary")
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
            show_error("share_failed", exc)
        else:
            st.toast(t("share_done"))
            st.rerun()


def destinations_page() -> None:
    page_head(t("dest_title"), t("dest_text"))
    try:
        destinations = all_known_destinations()
        covers = {
            row["destination"]: next((e["photo_url"] for e in get_entries(row["destination"]) if e.get("photo_url")), "")
            for row in destinations
        }
    except Exception as exc:  # noqa: BLE001 - database or network failure
        show_error("dest_failed", exc)
        return
    if not destinations:
        st.info(t("dest_empty"))
        return
    photos = lookup("cities", tuple(sorted(name for name, own in covers.items() if not own)[:50]))
    for start in range(0, len(destinations), 3):
        for column, row in zip(st.columns(3, gap="medium"), destinations[start:start + 3]):
            name = row["destination"]
            with column:
                markup(cover(covers[name] or photos.get(name, {}).get("url", ""), short_name(name)))
                if st.button(name, key=f"open_{name}", use_container_width=True):
                    go("destinations", name)
                markup(f'<p class="note">{t("dest_count", count=row["trip_count"])}</p>')
    footer(list(photos.values()))


@st.cache_data(show_spinner=False)
def suggestions(language: str) -> dict:
    return city_suggestions(language)


def trip_form() -> None:
    """The planning form. Runs the agent on submit and opens the new plan."""
    filled = state.get("filled") or {}  # from an earlier trip, see plan_again
    with st.form("travel_form"):
        with st.container(key="bar"):
            columns = st.columns(8, gap=None)
        origin = columns[0].text_input(t("origin"), placeholder=t("origin_hint"), key="form_origin", autocomplete="off")
        destination = columns[1].text_input(
            t("destination"), placeholder=t("destination_hint"), key="form_destination", autocomplete="off"
        )
        start_date = columns[2].date_input(
            t("departure"), value=filled.get("start_date") or datetime.date.today() + datetime.timedelta(days=30),
            min_value=datetime.date.today(), format="DD.MM.YYYY", key="form_start",
        )
        days = columns[3].number_input(t("days"), min_value=1, max_value=30, value=filled.get("days", 5), key="form_days")
        travelers = columns[4].number_input(t("travelers"), min_value=1, max_value=9, value=filled.get("travelers", 1), key="form_travelers")
        budget = columns[5].number_input(t("budget"), min_value=1, value=filled.get("budget", 1000), step=50, key="form_budget")
        currency = columns[6].selectbox(
            t("currency"), CURRENCIES, index=CURRENCIES.index(filled.get("currency", CURRENCIES[0])), key="form_currency"
        )
        submitted = columns[7].form_submit_button(t("generate"), type="primary", use_container_width=True)
        with st.expander(t("more_options")):
            left, right = st.columns([1, 2])
            style = left.selectbox(
                t("style"), STYLES, index=STYLES.index(filled.get("travel_style", STYLES[1])),
                format_func=lambda option: option_label(state.lang, option), key="form_style",
            )
            interests = right.multiselect(
                t("interests_label"), INTERESTS, default=filled.get("interests", ["Food", "Culture", "Shopping"]),
                format_func=lambda option: option_label(state.lang, option), key="form_interests",
            )
    with st.container(key="picker"):
        city_picker(key="city_picker", data=suggestions(state.lang))
    if not user_id:
        markup(f'<p class="note">{t("guest_note")}</p>')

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
    keep_draft()
    if result.saved and user_id:
        st.toast(t("saved"))
    go("plan")


def places_map(places: list[dict]) -> None:
    points = [
        {**place, "label": str(place["day"]), "day_name": day_label(place["day"], state.lang)}
        for place in places
    ]
    view = pdk.data_utils.compute_view([[p["lon"], p["lat"]] for p in points], view_proportion=1)
    view.zoom = min(view.zoom - 0.8, 13)  # leaves a margin so edge pins are not cut off
    st.pydeck_chart(pdk.Deck(
        map_style="light",
        initial_view_state=view,
        layers=[
            pdk.Layer("ScatterplotLayer", points, get_position="[lon, lat]", get_fill_color=[23, 57, 47],
                      get_line_color=[255, 255, 255], stroked=True, line_width_min_pixels=2,
                      get_radius=1, radius_min_pixels=14, radius_max_pixels=14, pickable=True),
            pdk.Layer("TextLayer", points, get_position="[lon, lat]", get_text="label", get_size=14,
                      get_color=[255, 255, 255], font_weight=700),
        ],
        tooltip={"text": "{day_name}: {name}"},
    ), height=300)
    markup(f'<p class="note">{t("map_note")}</p>')


def change_plan(trip: dict, request: str) -> bool:
    """Lets the agent change the open plan. False if that failed."""
    if not user_id and not take_guest_run():
        st.warning(t("guest_limit"))
        return False
    result = run_with_progress(
        lambda on_event: refine_travel_plan(
            state.thread_id, request, trip, user_id=owner_id(), language=trip["language"], on_event=on_event
        ),
        "refine_failed",
    )
    if result is None:
        return False
    trip["plan"], trip["saved"] = result.plan, result.saved
    trip["days"] = result.days or trip["days"]
    if result.places is not None:
        trip["places"] = result.places
    state.agent_steps = agent_log.add_change(state.agent_steps, result.steps, request)
    keep_draft()
    if result.saved and user_id:
        st.toast(t("saved"))
    return True


def refine_section(trip: dict) -> None:
    with st.container(key="change"), st.form("refine_form", clear_on_submit=True):
        field, button = st.columns([5, 1], gap=None)
        request = field.text_input(t("refine_title"), placeholder=t("refine_hint"), label_visibility="collapsed")
        submitted = button.form_submit_button(t("refine_button"), type="primary", use_container_width=True)
    if not submitted:
        return
    if not request.strip():
        st.warning(t("refine_empty"))
        return
    if change_plan(trip, request.strip()):
        st.rerun()


@st.cache_data(ttl=15, show_spinner=False)
def _opinions(trip_id: str) -> list[dict]:
    return get_opinions(trip_id)


def opinions_of(trip_id: str) -> list[dict] | None:
    """None if they cannot be read; the plan itself then still works."""
    try:
        return _opinions(trip_id)
    except Exception as exc:  # noqa: BLE001 - database or network failure
        logger.warning("Could not read the opinions: %s", exc)
        return None


def apply_opinions(trip: dict) -> None:
    rows = opinions_of(trip["id"]) or []
    if needs_update(rows, trip["places"]) and change_plan(trip, change_request(rows, trip["places"])):
        try:
            if trip["saved"]:
                mark_applied([row for row in rows if not row["applied"]])
        except Exception as exc:  # noqa: BLE001 - the plan is already changed and saved
            logger.error("Could not mark the opinions: %s", exc)
        _opinions.clear(trip["id"])
        st.rerun()


def plan_again(trip: dict) -> None:
    """Back to the form with the same trip filled in, for choosing other dates."""
    state.form_origin, state.form_destination = trip["origin"], trip["destination"]
    filled = {key: trip[key] for key in ("days", "travelers", "currency", "travel_style", "interests")}
    filled["budget"] = max(1, int(trip["budget"]))
    if trip["start_date"] and trip["start_date"] >= datetime.date.today():
        filled["start_date"] = trip["start_date"]
    st.toast(t("dates_pick"))
    go("home", filled=filled)


def trip_dates(trip: dict) -> str:
    return format_range(state.lang, trip["start_date"], return_date(trip["start_date"], trip["days"]))


def vote_row(name: str, wants: str, skips: str) -> str:
    return (f"<div><b>{html.escape(name)}</b>"
            + (f'<span class="want">{html.escape(wants)}</span>' if wants else "")
            + (f'<span class="skip">{html.escape(skips)}</span>' if skips else "") + "</div>")


# Looks for new opinions by itself, so the owner sees them come in.
@st.fragment(run_every=20)
def opinion_results(trip: dict, names: dict[str, str], owner: bool) -> None:
    trip_id = trip["id"] if owner else trip["shared"]
    rows = opinions_of(trip_id) or []
    votes = tally(rows, trip["places"])
    can, cannot = date_votes(rows) if trip["start_date"] else ([], [])
    if not rows:
        if owner:
            markup(f'<p class="note">{t("friends_none")}</p>')
        return
    if not owner:
        if not (votes or can or cannot or any(row["comment"] for row in rows)):
            return
        markup(f'<h2>{t("friends_title_shared")}</h2>')
    people = lambda key, authors: f'{t(key)}: {", ".join(authors)}' if authors else ""  # noqa: E731
    table = [vote_row(trip_dates(trip), people("dates_fit", can), people("dates_clash", cannot))] if can or cannot else []
    table += [vote_row(names.get(name, name), people("friends_want", wants), people("friends_skip", skips))
              for name, wants, skips in votes]
    if table:  # st.html, because Markdown in what visitors write must not turn into links or pictures
        st.html(f'<div class="votes">{"".join(table)}</div>')
    for number, row in enumerate(rows):
        if not (row["comment"] or owner):
            continue
        with st.container(key=f"opinion_{number}", horizontal=True, vertical_alignment="center"):
            note = html.escape(row["comment"]) or t("friends_only_votes")
            st.html(f'<p class="friend{"" if row["comment"] else " quiet"}"><b>{html.escape(row["author"])}</b> {note}</p>')
            if owner and st.button(t("friends_delete"), key=f"opinion_delete_{number}", type="tertiary"):
                try:
                    delete_opinion(trip_id, row["visitor"])
                except Exception as exc:  # noqa: BLE001 - database or network failure
                    show_error("friends_delete_failed", exc)
                else:
                    _opinions.clear(trip_id)
                    st.rerun(scope="fragment")
    if not owner:
        return
    clash = len(cannot) > len(can)
    if clash:
        markup(f'<p class="note">{t("dates_clash_note")}</p>')
        if st.button(t("dates_again"), key="dates_again", type="primary"):
            plan_again(trip)
    if needs_update(rows, trip["places"]):
        if st.button(t("friends_apply"), key="opinions_apply", type="secondary" if clash else "primary"):
            state.apply_opinions = state.scroll_top = True
            st.rerun()
        markup(f'<p class="note">{t("friends_apply_note")}</p>')
        return
    if not clash:
        markup(f'<p class="note">{t("friends_settled")}</p>')
    seen = [row for row in rows if not row["applied"]]
    if seen:  # they ask for no change, so they are no longer new
        try:
            mark_applied(seen)
            _opinions.clear(trip_id)
        except Exception as exc:  # noqa: BLE001 - tried again at the next refresh
            logger.warning("Could not mark the opinions: %s", exc)


def ask_friends(trip: dict, names: dict[str, str]) -> None:
    """Where the owner shares the plan and sees what the friends say. Needs no account."""
    with st.container(key="opinions"):
        st.header(t("ask_title"), anchor="ask")
        if not trip.get("id"):
            markup(f'<p>{t("ask_text")}</p>')
            if st.button(t("ask_create"), key="ask_create", type="primary"):
                try:
                    store_trip(trip)
                except Exception as exc:  # noqa: BLE001 - database or network failure
                    show_error("ask_failed", exc)
                else:
                    keep_draft()
                    st.rerun()
            markup(f'<p class="note">{t("ask_privacy")}</p>')
            return
        link = share_link(trip["id"])
        markup(f'<p>{t("ask_send")}</p>')
        with st.container(key="ask_link", horizontal=True, vertical_alignment="center"):
            st.code(link, language=None)
            message = t("ask_message", place=short_name(trip["destination"]), link=link)
            st.link_button(t("ask_whatsapp"), f"https://wa.me/?{urlencode({'text': message})}")
        opinion_results(trip, names, owner=True)


def opinion_form(trip: dict, names: dict[str, str]) -> None:
    """What a friend who opened the share link fills in."""
    trip_id = trip["shared"]
    rows = opinions_of(trip_id)
    if rows is None:
        return
    mine = next((row for row in rows if row["visitor"] == state.visitor), None)
    places = list({place["name"]: place for place in trip["places"]}.values())
    if state.get("opinion_filled") != (trip_id, state.visitor):  # what this browser said earlier
        state.opinion_filled = (trip_id, state.visitor)
        state.opinion_name = mine["author"] if mine else ""
        state.opinion_comment = mine["comment"] if mine else ""
        state.vote_dates = mine["votes"].get(DATES) if mine else None
        for number, place in enumerate(places):
            state[f"vote_{number}"] = mine["votes"].get(place["name"]) if mine else None
    st.header(t("opinion_title"), anchor="opinion")
    markup(f'<p class="lede">{t("opinion_text")}</p>')
    with st.form("opinion_form"):
        author = st.text_input(t("opinion_name"), key="opinion_name", max_chars=MAX_NAME)
        votes, day = {}, None
        if trip["start_date"]:
            with st.container(key="vote_row_dates", horizontal=True, vertical_alignment="center"):
                markup(f'<p class="vote-place">{t("dates_ask", dates=trip_dates(trip))}</p>')
                fits = st.segmented_control(
                    t("dates_ask", dates=trip_dates(trip)), [True, False], key="vote_dates", label_visibility="collapsed",
                    format_func=lambda fits: t("dates_yes" if fits else "dates_no"),
                )
            if fits is not None:
                votes[DATES] = fits
        for number, place in enumerate(places):
            if place["day"] != day:
                day = place["day"]
                markup(f'<p class="vote-day">{day_label(day, state.lang)}</p>')
            name = names.get(place["name"], place["name"])
            with st.container(key=f"vote_row_{number}", horizontal=True, vertical_alignment="center"):
                markup(f'<p class="vote-place">{html.escape(name)}</p>')
                vote = st.segmented_control(
                    name, [True, False], key=f"vote_{number}", label_visibility="collapsed",
                    format_func=lambda want: t("opinion_yes" if want else "opinion_no"),
                )
            if vote is not None:
                votes[place["name"]] = vote
        comment = st.text_area(t("opinion_comment"), key="opinion_comment", placeholder=t("opinion_hint"), max_chars=MAX_COMMENT)
        sent = st.form_submit_button(t("opinion_resend" if mine else "opinion_send"), type="primary")
    if not sent:
        if mine:
            with st.container(key="keep", horizontal=True, vertical_alignment="center"):
                markup(f'<p>{t("opinion_thanks")}</p>')
                if st.button(t("sample_own"), key="shared_own"):
                    go("home")
        return
    if not author.strip():
        st.warning(t("opinion_need_name"))
    elif not votes and not comment.strip():
        st.warning(t("opinion_need_text"))
    else:
        try:
            save_opinion(trip_id, state.visitor, author, votes, comment)
        except TooManyOpinions:
            st.warning(t("opinion_full"))
        except Exception as exc:  # noqa: BLE001 - database or network failure
            show_error("opinion_failed", exc)
        else:
            _opinions.clear(trip_id)
            st.toast(t("opinion_sent"))
            st.rerun()


def booking_section(trip: dict, undecided: bool = False) -> None:
    start, end = trip["start_date"], return_date(trip["start_date"], trip["days"])
    needs_ticket = short_name(trip["origin"]).lower() != short_name(trip["destination"]).lower()
    if not needs_ticket and end == start:
        return
    markup(f'<h2>{t("book_title")}</h2>')
    if undecided:
        markup(f'<p class="note">{t("book_wait")}</p>')
    if needs_ticket:
        st.link_button(
            t("book_flights"),
            google_flights_link(trip["origin"], trip["destination"], start, end, trip["travelers"]),
            use_container_width=True,
        )
    if end > start:  # a day trip needs no hotel
        st.link_button(
            t("book_hotels"), booking_hotels_link(trip["destination"], start, end, trip["travelers"]),
            use_container_width=True,
        )
    markup(f'<p class="note">{t("book_note")}</p>')


def day_stops(trip: dict, number: int, names: dict) -> str:
    """The sights of a day with their hours on that date and the way from one to the next. What
    no source knows is said, not guessed."""
    key = tuple((place["day"], place["name"], place["lat"], place["lon"]) for place in trip["places"])
    facts, ways = lookup("facts", key), lookup("ways", key)
    date = trip["start_date"] + datetime.timedelta(days=number - 1) if trip["start_date"] else None
    rows = []
    for i, place in enumerate(trip["places"]):
        if place["day"] != number:
            continue
        fact = facts.get(place["name"], {})
        hours = hours_on(fact["hours"], date) if fact.get("hours") and date else None
        if hours:
            about = [t("stop_all_day") if hours == "00:00-24:00" else t("stop_open", hours=hours.replace("-", "–").replace(",", ", "))]
        elif hours == "":
            about = [f'<strong>{t("stop_closed")}</strong>']
        else:
            about = [t("stop_unknown" if date else "stop_no_date")]
        if hours is not None and fact["checked"]:
            about.append(t("stop_checked", date="{1}.{0}".format(*fact["checked"].split("-"))))
        if fact.get("fee"):
            about.append(t("stop_fee_" + fact["fee"]) if fact["fee"] in ("yes", "no") else t("stop_fee", fee=html.escape(fact["fee"])))
        if fact.get("website"):
            about.append(f'<a href="{html.escape(fact["website"])}" target="_blank" rel="noopener">{t("stop_website")}</a>')
        rows.append(f'<li><b>{html.escape(names.get(place["name"], place["name"]))}</b><span>{", ".join(about)}</span></li>')
        if i in ways:
            km = f'{ways[i]["km"]}'
            rows.append(f'<li class="way">{t("way_" + ways[i]["by"], minutes=ways[i]["minutes"], km=km.replace(".", ",") if state.lang == "tr" else km)}</li>')
    return f'<ul class="stops">{"".join(rows)}</ul>' if rows and (facts or ways) else ""


def day_forecast(trip: dict, number: int) -> str:
    """Only for the days that a forecast reaches."""
    today = datetime.date.today()
    date = trip["start_date"] + datetime.timedelta(days=number - 1) if trip["start_date"] else None
    if not date or not trip["places"] or not 0 <= (date - today).days < FORECAST_DAYS:
        return ""
    here = trip["places"][0]
    day = lookup("forecast", (today.isoformat(), here["lat"], here["lon"])).get(date.isoformat())
    return f'<p class="when">{t("day_forecast", **day)}</p>' if day else ""


def day_card(trip: dict, number: int, title: str, body: str, photo: dict | None, sight: str, names: dict) -> None:
    label = day_label(number, state.lang)
    if photo:
        picture = f'<img src="{html.escape(photo["url"])}" alt="{html.escape(sight)}">'
    else:
        picture = f"<span>{label}</span>"
    when = label
    if trip["start_date"]:
        when += f', {format_day(state.lang, trip["start_date"] + datetime.timedelta(days=number - 1))}'
    slots = day_slots(body)
    # The blank lines make Markdown resume inside the HTML.
    text = "".join(
        f"<div class=\"slot\"><b>{md(name)}</b><div>\n\n{md(line)}\n\n</div></div>" for name, line in slots
    ) or f"\n\n{md(body)}\n\n"
    stops = [place["name"] for place in trip["places"] if place["day"] == number]
    route = ""
    if stops:
        address = html.escape(map_link(stops, short_name(trip["destination"])))
        route = f'<p class="route"><a href="{address}" target="_blank">{t("map_route" if len(stops) > 1 else "map_open")}</a></p>'
    markup(f'<div class="day"><div class="pic">{picture}</div><div class="txt"><p class="when">{when}</p>{day_forecast(trip, number)}'
           f"<h3>{md(title) or label}</h3>{text}{day_stops(trip, number, names)}{route}</div></div>")


def budget_total(budget: Budget) -> float:
    return sum(amount for _, _, amount in budget.items)


def budget_sums(budget: Budget, trip: dict) -> list[tuple[str, float, str]]:
    total = budget_total(budget)
    left = trip["budget"] - total
    sums = [("sum_total", total, "")]
    if trip["travelers"] > 1:
        sums.append(("sum_person", total / trip["travelers"], ""))
    return [*sums, ("sum_left", left, "") if left >= 0 else ("sum_over", -left, "over")]


def cost_strip(budget: Budget, trip: dict) -> None:
    """The cost before anything else, in one place."""
    total, *others = budget_sums(budget, trip)
    facts = [(t("cost_total"), money(total[1], trip["currency"]), "")]
    facts += [(t(key), money(amount, trip["currency"]), kind) for key, amount, kind in others]
    facts.append((t("log_duration"), t("duration_value", days=trip["days"], nights=trip["days"] - 1) if trip["days"] > 1 else t("day_trip"), ""))
    # Only the way there makes this row more than bus tickets, so not for a trip in the traveler's own city.
    journey = trip["origin"] and plain(trip["origin"]) != plain(trip["destination"]) and any(
        name.casefold() in ("transport", "ulaşım") and amount for name, _, amount in budget.items)
    markup('<div class="cost">' + "".join(
        f'<div class="{kind}"><span>{label}</span><b>{value}</b></div>' for label, value, kind in facts)
        + f'<p>{t("cost_with_journey") + " " if journey else ""}{t("cost_estimate")}</p></div>')


def budget_section(budget: Budget, trip: dict) -> None:
    """The plan's budget table as bars. The sums are worked out here, so they
    are right even when the agent copied one wrong."""
    largest = max(amount for _, _, amount in budget.items) or 1
    bars = "".join(
        f'<div class="bar"><span>{md(name)}</span><b>{money(amount, trip["currency"])}</b>'
        f'<i><u style="width:{amount / largest:.0%}; --c:{BAR_COLORS[i % len(BAR_COLORS)]}"></u></i></div>'
        for i, (name, _, amount) in enumerate(budget.items)
    )
    rows = "".join(
        f'<div class="{kind}"><span>{t(key)}</span><span>{money(amount, trip["currency"])}</span></div>'
        for key, amount, kind in budget_sums(budget, trip)
    )
    markup(f'<h2>{t("budget_title")}</h2>')
    markup(f'<div class="bars">{bars}</div><div class="sums">{rows}</div>')
    if budget.note:
        st.markdown(md(budget.note))
    markup(f'<p class="note">{t("estimate_note")}</p>')


def weather_section(weather: dict, month: int) -> None:
    rain = f'{weather["avg_daily_precip_mm"]}'
    markup(
        '<div class="weather"><h3>'
        + t("weather_title", month=in_month(state.lang, month), low=round(weather["avg_low_c"]), high=round(weather["avg_high_c"]))
        + "</h3><p>"
        + t("weather_text", years=weather["years_used"].replace("-", "–"), rain=rain.replace(".", ",") if state.lang == "tr" else rain)
        + "</p></div>"
    )


def trip_facts(trip: dict) -> list[str]:
    facts = [t("trip_from", origin=trip["origin"])] if trip["origin"] else []
    if trip["start_date"]:
        facts.append(format_range(state.lang, trip["start_date"], return_date(trip["start_date"], trip["days"])))
    return facts + [
        t("duration_value", days=trip["days"], nights=trip["days"] - 1) if trip["days"] > 1 else t("day_trip"),
        travelers_text(trip["travelers"]),
        money(trip["budget"], trip["currency"]),
    ]


def book_section(trip: dict, sights: dict, intros: dict, cover: dict | None, budgets: list[Budget | None]) -> None:
    """The invitation to the plan as a book. The book itself opens in the browser, without a rerun."""
    book = book_pages(trip, state.lang, sights, intros, cover, budgets)
    budget = next(filter(None, budgets), None)
    if budget:
        largest = max(amount for _, _, amount in budget.items) or 1
        book["budget"] = {
            "items": [{"name": name.replace("*", ""), "amount": money(amount, trip["currency"]), "share": amount / largest}
                      for name, _, amount in budget.items],
            "sums": [{"name": t(key), "amount": money(amount, trip["currency"]), "over": kind == "over"}
                     for key, amount, kind in budget_sums(budget, trip)],
        }
    labels = {name: translate(state.lang, f"tripbook_{name}") for name in BOOK_LABELS}
    trip_book(key="trip_book", data={
        **book, "language": state.lang, "city": short_name(trip["destination"]), "facts": " · ".join(trip_facts(trip)),
        "labels": {**labels, "budget": t("budget_title"), "estimate": t("estimate_note")},
    })


def plan_hero(trip: dict, photo: dict | None) -> None:
    if photo:
        url = re.sub(r"[\"'\\<>()\s]", lambda match: f"%{ord(match[0]):02X}", photo["url"])
        st.html(
            "<style>.st-key-plan_hero { background-image: linear-gradient(to top, rgba(12,32,26,.9) 5%, "
            f'rgba(12,32,26,.45) 50%, rgba(12,32,26,0) 85%), url("{url}"); }}</style>'
        )
    with st.container(key="plan_hero"):
        markup(f'<h1>{html.escape(short_name(trip["destination"]))}</h1>'
               f'<p class="hero-text">{html.escape(" · ".join(trip_facts(trip)))}</p>')
        if trip.get("shared") and opinions_of(trip["shared"]) is not None:
            markup(f'<a class="hero-link" href="#opinion">{t("shared_ask")}</a>')
        elif trip.get("sample") or trip.get("shared"):
            if st.button(t("sample_own"), type="primary"):
                go("home")
        else:
            refine_section(trip)
            if state.pop("apply_opinions", False) and trip.get("id"):
                apply_opinions(trip)


def plan_page(trip: dict) -> None:
    parts = split_plan(trip["plan"])
    title, overview = split_title(parts.overview)
    sections = split_sections(parts.extras)
    budgets = [read_budget(body) for _, body in sections]

    sights = lookup("sights", tuple(sorted({place["name"] for place in trip["places"]})))
    intros = lookup("intros", (state.lang, *sorted({place["name"] for place in trip["places"]}))) if trip["places"] else {}
    names = {place: intro["name"] for place, intro in intros.items()}  # in the visitor's language
    of_day: dict[int, str] = {}
    for place in trip["places"]:
        if place["name"] in sights:
            of_day.setdefault(place["day"], place["name"])
    city = lookup("cities", (trip["destination"],)).get(trip["destination"])
    hero = city or next(iter(sights.values()), None)

    plan_hero(trip, hero)
    with st.container(key="plan_body"):
        if trip.get("sample"):
            markup(f'<p class="note">{t("sample_note")}</p>')
        elif trip.get("shared"):
            asks = opinions_of(trip["shared"]) is not None
            markup(f'<p class="lede">{t("shared_note_ask" if asks else "shared_note")}</p>')
        elif user_id and not trip["saved"]:
            st.warning(t("not_saved"))
        for budget in filter(None, budgets):
            cost_strip(budget, trip)
        total = sum(budget_total(budget) for budget in budgets if budget)
        if total > trip["budget"]:
            mine = not (trip.get("sample") or trip.get("shared"))
            with st.container(key="overrun"):
                markup("<b>" + t(
                    "over_budget", total=money(total, trip["currency"]), budget=money(trip["budget"], trip["currency"])
                ) + "</b>" + (f'<p>{t("over_budget_hint")}</p>' if mine else ""))
                if mine and st.button(t("cheaper"), type="primary") and change_plan(
                        trip, t("cheaper_request", budget=money(trip["budget"], trip["currency"]))):
                    st.rerun()
        if state.get("agent_steps"):
            markup(agent_log.status(state.agent_steps, state.lang))

        main, side = st.columns([2, 1], gap="large")
        with main:
            markup(f'<h2>{md(title) or t("days_title")}</h2>')
            if overview:
                st.markdown(md(overview))
            if state.get("remembered_trips"):
                st.caption(t("memory_note", places=", ".join(row["destination"] for row in state.remembered_trips)))
            own = not (trip.get("sample") or trip.get("shared"))
            answers = (opinions_of(trip["id"]) if own and trip.get("id") else None) or []
            # Several travelers have to agree, so they are asked before the plan is read
            # to the end. Somebody who travels alone finds the same box below the days.
            asks_first = trip["travelers"] > 1 or bool(answers)
            if own and asks_first:
                ask_friends(trip, names)
            if trip["places"] and parts.days:
                book_section(trip, sights, intros, hero, budgets)
            for number, day_title, body in parts.days:
                sight = of_day.get(number, "")
                day_card(trip, number, day_title, body, sights.get(sight), sight, names)
            if trip["places"] and parts.days:
                markup(f'<p class="note">{t("map_data")}</p>')
            if own and not asks_first:
                ask_friends(trip, names)
            if trip.get("shared"):
                opinion_form(trip, names)
                with st.container(key="opinions"):
                    opinion_results(trip, names, owner=False)
        with side:
            st.download_button(
                t("download_pdf"), data=pdf_bytes(trip["plan"], trip["language"]), file_name="travel_plan.pdf",
                mime="application/pdf", icon=":material/download:", use_container_width=True,
            )
            if trip["start_date"]:
                st.download_button(
                    t("calendar"), data=ics_bytes(trip["plan"], short_name(trip["destination"]), trip["start_date"], trip["language"]),
                    file_name="travel_plan.ics", mime="text/calendar", icon=":material/event:", use_container_width=True,
                )
            if own and not asks_first:
                markup(f'<a class="side-link" href="#ask">{t("ask_title")}</a>')
            if own and not user_id:
                with st.container(key="keep"):
                    markup(f'<p>{t("guest_shared" if trip.get("id") else "guest_not_saved")}</p>')
                    if st.button(t("sign_in_save"), key="sign_in_save"):
                        st.login()
            if trip["places"]:
                markup(f'<h2>{t("map_title")}</h2>')
                places_map(trip["places"])
            for budget in filter(None, budgets):
                budget_section(budget, trip)
            if trip["start_date"]:
                weather = lookup("weather", (trip["destination"], trip["start_date"].month))
                if weather:
                    weather_section(weather, trip["start_date"].month)
            for (heading, body), budget in zip(sections, budgets):
                if not budget:
                    markup(f"<h2>{md(heading)}</h2>")
                    st.markdown(md(body))
            if trip["start_date"]:
                booking_section(trip, undecided=needs_update(answers, trip["places"]))

        if state.get("agent_steps"):
            st.html(agent_log.render(state.agent_steps, state.lang))
        if user_id and trip.get("id") and st.button(t("see_memories", place=trip["destination"])):
            go("destinations", trip["destination"])
    footer([photo for photo in (hero, *(sights[name] for name in of_day.values())) if photo])


if "started" not in state:
    state.started = True
    if st.query_params.get("plan"):
        open_shared(st.query_params["plan"])

navigation()
page_effects()
if state.get("link_failed"):  # stays until the visitor goes on, the page redraws itself at the start
    with st.container(key="notice"):
        st.warning(t("shared_missing"))
if state.page == "plan" and state.trip:
    plan_page(state.trip)
elif state.page in ("home", "plan"):
    home_page()
elif state.page == "trips":
    trips_page()
elif not user_id:
    sign_in_wall()
elif state.selected_destination:
    destination_page(state.selected_destination)
else:
    destinations_page()
