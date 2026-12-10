import datetime

import streamlit as st

from agent import generate_travel_plan
from links import booking_hotels_link, google_flights_link

st.set_page_config(page_title="AI Travel Planning Agent", page_icon="✈️", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 2.5rem; max-width: 900px; }
    h1, h2, h3 { font-weight: 700; }
    table { border-radius: 10px; overflow: hidden; }
    thead tr th { background-color: #14213D !important; color: #FBFBF8 !important; }
    tbody tr:nth-child(even) { background-color: #F2ECE0; }
    .hero { text-align: center; padding: 3rem 1rem 1rem 1rem; }
    .hero .emoji { font-size: 3.5rem; }
    .hero h1 { font-size: 2.6rem; margin: 0.5rem 0 0.25rem 0; }
    .hero p { font-size: 1.1rem; color: #4A5568; max-width: 560px; margin: 0 auto; }
    .pill-row { display:flex; gap:0.5rem; justify-content:center; margin: 1.25rem 0 2rem 0; flex-wrap: wrap; }
    .pill { background:#F2ECE0; color:#14213D; padding:0.35rem 0.9rem; border-radius:999px; font-size:0.85rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "started" not in st.session_state:
    st.session_state.started = False

if not st.session_state.started:
    st.markdown(
        """
        <div class="hero">
            <div class="emoji">✈️</div>
            <h1>AI Travel Planning Agent</h1>
            <p>Your personal AI-powered travel assistant — a custom itinerary
            and budget in seconds.</p>
        </div>
        <div class="pill-row">
            <span class="pill">🗺️ Personalized itinerary</span>
            <span class="pill">💶 Itemized budget</span>
            <span class="pill">🔎 Real flight &amp; hotel links</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, center, _ = st.columns([1, 1, 1])
    with center:
        if st.button("Start Planning →", type="primary", use_container_width=True):
            st.session_state.started = True
            st.rerun()
else:
    header_col, back_col = st.columns([5, 1])
    with header_col:
        st.markdown("## 🌍 Plan Your Next Trip")
    with back_col:
        if st.button("← Back"):
            st.session_state.started = False
            st.rerun()

    with st.container(border=True):
        with st.form("travel_form"):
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

            c5, c6 = st.columns(2)
            with c5:
                budget = st.number_input("💰 Total budget", min_value=1.0, value=600.0, step=50.0)
            with c6:
                currency = st.selectbox("💱 Currency", ["EUR", "USD", "TRY", "GBP"])

            interests = st.multiselect(
                "❤️ Your interests",
                ["Food", "Culture", "Shopping", "Nature", "History", "Adventure", "Nightlife", "Art"],
                default=["Food", "Culture", "Shopping"],
            )
            travel_style = st.selectbox("🎒 Travel style", ["Budget", "Balanced", "Luxury"])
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
                    st.session_state.plan = generate_travel_plan(
                        destination.strip(), int(days), float(budget), interests,
                        travel_style, currency, origin.strip(), start_date
                    )
                    st.session_state.destination = destination.strip()
                    st.session_state.origin = origin.strip()
                    st.session_state.start_date = start_date
                    st.session_state.return_date = start_date + datetime.timedelta(days=int(days))
                except Exception as exc:
                    st.error(f"Could not generate the plan: {exc}")
                    st.info("Check your API key, model access, and Gemini usage quota.")

    if st.session_state.get("plan"):
        st.divider()
        st.markdown(f"### 🧭 Your Travel Plan: {st.session_state.get('destination', 'Trip')}")
        with st.container(border=True):
            st.markdown(st.session_state.plan)
        st.download_button(
            "⬇️ Download Plan (.md)",
            data=st.session_state.plan,
            file_name="travel_plan.md",
            mime="text/markdown",
        )

        st.divider()
        st.markdown("### 🧳 Book your trip")
        st.caption(
            "These open real, pre-filled search results on Google Flights and Booking.com. "
            "This app does not book or charge anything itself — you review the real options "
            "and complete the purchase yourself, with your own payment details, on their site."
        )
        flights_url = google_flights_link(
            st.session_state.origin, st.session_state.destination,
            st.session_state.start_date, st.session_state.return_date,
        )
        hotels_url = booking_hotels_link(
            st.session_state.destination,
            st.session_state.start_date, st.session_state.return_date,
        )
        col1, col2 = st.columns(2)
        with col1:
            st.link_button("✈️ Search flights on Google Flights", flights_url, use_container_width=True)
        with col2:
            st.link_button("🏨 Search hotels on Booking.com", hotels_url, use_container_width=True)
