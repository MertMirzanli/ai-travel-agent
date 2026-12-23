import datetime
import math

import requests
from mcp.server import MCPServer

import travel_guide

mcp = MCPServer("travel-budget")

EXCHANGE_RATE_API = "https://api.frankfurter.dev/v1/latest"
GEOCODING_API = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_WEATHER_API = "https://archive-api.open-meteo.com/v1/archive"
CLIMATE_YEARS_BACK = 3
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
# Wikipedia allows 200 requests a minute instead of 10 when the client says where it can be reached.
WIKIPEDIA_HEADERS = {
    "User-Agent": "AITravelAgent/1.0 (https://ai-travel-agent-uvzappfqwuehunrwwa6mtma.streamlit.app/) python-requests"
}
MAX_PLACES = 60
WIKIPEDIA_BATCH = 50
MAX_KM_FROM_CITY = 150
MAX_KM_BETWEEN_SIGHTS = 40  # of one day
SMALL_PLACE = 50_000  # inhabitants
MAX_KM_FROM_REGION = 1500


@mcp.tool()
def calculate_travel_budget(
    return_ticket_per_person: float,
    local_transport_per_person_per_day: float,
    room_per_night: float,
    food_per_person_per_day: float,
    attractions_per_person: float,
    other_total: float,
    travelers: int,
    days: int,
    total_budget: float,
    prices_currency: str,
    budget_currency: str,
) -> dict:
    """Add up what a trip really costs, in the user's currency, and compare it
    with their budget. Pass honest unit prices for this route and season; do
    NOT lower them to make the total fit. `return_ticket_per_person` is the
    round trip from the origin city to the destination (0 only if they are the
    same city), `room_per_night` is one double room, and the nights and rooms
    are worked out here. `prices_currency` is the currency the unit prices above
    are written in; it has to be the budget's, also on trips inside one country."""
    if prices_currency.strip().upper() != budget_currency.strip().upper():
        return {"error": f"Convert every price from {prices_currency} to {budget_currency} and call this again."}
    prices = (return_ticket_per_person, local_transport_per_person_per_day, room_per_night,
              food_per_person_per_day, attractions_per_person, other_total, total_budget)
    if any(value < 0 for value in prices):
        return {"error": "Budget and costs must be non-negative."}
    if travelers < 1 or days < 1:
        return {"error": "travelers and days must be at least 1."}
    rooms = math.ceil(travelers / 2)
    costs = {
        "transport": round(travelers * (return_ticket_per_person + local_transport_per_person_per_day * days)),
        "accommodation": round(rooms * (days - 1) * room_per_night),
        "food": round(travelers * days * food_per_person_per_day),
        "attractions": round(travelers * attractions_per_person),
        "other": round(other_total),
    }
    total = sum(costs.values())
    remaining = round(total_budget - total)
    result = {
        "currency": budget_currency.strip().upper(),
        "breakdown": costs,
        "estimated_total": total,
        "per_person": round(total / travelers),
        "total_budget": total_budget,
        "remaining_budget": remaining,
        "within_budget": remaining >= 0,
    }
    if remaining < 0:
        result["what_to_do"] = (
            f"The trip costs about {-remaining} more than the budget. Keep these numbers in the table and tell the "
            "traveler plainly in the overview, with one realistic way to lower the cost."
        )
    return result


@mcp.tool()
def get_exchange_rate(amount: float, from_currency: str, to_currency: str) -> dict:
    """Convert an amount from one currency to another using live, real exchange
    rates. Call this once per plan with the budget's currency and the local
    currency at the destination, also when they are the same."""
    from_currency = from_currency.strip().upper()
    to_currency = to_currency.strip().upper()

    if from_currency == to_currency:
        return {
            "amount": amount, "from_currency": from_currency, "to_currency": to_currency,
            "converted_amount": amount, "rate_date": None,
        }

    try:
        response = requests.get(
            EXCHANGE_RATE_API,
            params={"amount": amount, "from": from_currency, "to": to_currency},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()
        converted = data["rates"][to_currency]
    except (requests.RequestException, KeyError, ValueError) as exc:
        return {"error": f"Could not fetch a live exchange rate: {exc}"}

    return {
        "amount": amount,
        "from_currency": from_currency,
        "to_currency": to_currency,
        "converted_amount": round(converted, 2),
        "rate_date": data.get("date"),
    }


def _geocode(destination: str) -> dict | None:
    """Finds "City" or "City, Country" on the map.

    The geocoder's first result is not always the right one. "Bāli", a suburb
    in India, ranks above "Bali", and "Valencia" is in Spain unless the traveler
    wrote "Valencia, Venezuela". Regions it does not know come back as some
    village of that name ("Cappadocia" is one in Italy), so Wikipedia is asked
    about those."""
    city, _, region = (part.strip() for part in destination.partition(","))
    region = region.split(",")[-1].strip().casefold()
    if not city:
        return None
    response = requests.get(
        GEOCODING_API,
        params={"name": city, "count": 10, "language": "en", "format": "json"},
        timeout=5,
    )
    response.raise_for_status()
    results = response.json().get("results") or []
    matches = [r for r in results if r["name"].casefold() == city.casefold()] or results
    in_region = [r for r in matches if region and region in f"{r.get('country')} {r.get('admin1')}".casefold()]
    if in_region:
        return in_region[0]
    place = matches[0] if matches else None

    is_village = place and str(place.get("feature_code", "PPL")).startswith("PPL") and (place.get("population") or 0) < SMALL_PLACE
    if is_village or not place:
        try:
            spot = _wikipedia_coordinates([city.replace("|", " ")]).get(city)
        except (requests.RequestException, KeyError, ValueError):
            spot = None
        if spot and (not place or _distance_km(place["latitude"], place["longitude"], *spot) > MAX_KM_FROM_CITY):
            return {"name": city, "latitude": spot[0], "longitude": spot[1], "feature_code": "RGN"}
    return place


@mcp.tool()
def get_climate_normals(destination: str, month: int) -> dict:
    """Look up REAL historical weather for a destination in a given calendar
    month (1=January .. 12=December), averaged over the last few complete
    years. Pass the destination's English name (e.g. "Athens", not "Atina") and
    the month number of the traveler's departure date. This is a
    historical average, not a forecast for their specific trip — always
    present it that way ("typically", "on average"), never as a guaranteed
    prediction for their exact dates."""
    if not isinstance(month, int) or not (1 <= month <= 12):
        return {"error": "month must be an integer from 1 to 12."}

    try:
        place = _geocode(destination)
        if place is None:
            return {"error": f"Could not find coordinates for '{destination}'."}
        latitude, longitude = place["latitude"], place["longitude"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        return {"error": f"Could not geocode destination: {exc}"}

    end_year = datetime.date.today().year - 1
    start_year = end_year - CLIMATE_YEARS_BACK + 1

    try:
        response = requests.get(
            ARCHIVE_WEATHER_API,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "start_date": datetime.date(start_year, 1, 1).isoformat(),
                "end_date": datetime.date(end_year, 12, 31).isoformat(),
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
                "timezone": "UTC",
            },
            timeout=10,
        )
        response.raise_for_status()
        daily = response.json()["daily"]
        dates, highs, lows, precip = (
            daily["time"], daily["temperature_2m_max"],
            daily["temperature_2m_min"], daily["precipitation_sum"],
        )
    except (requests.RequestException, KeyError, ValueError) as exc:
        return {"error": f"Could not fetch historical weather: {exc}"}

    month_highs, month_lows, month_precip = [], [], []
    for date_str, high, low, rain in zip(dates, highs, lows, precip):
        if high is None or low is None:
            continue
        if datetime.date.fromisoformat(date_str).month == month:
            month_highs.append(high)
            month_lows.append(low)
            month_precip.append(rain if rain is not None else 0.0)

    if not month_highs:
        return {"error": f"No historical weather data found for month {month}."}

    matched_name = place.get("name", destination)
    matched_country = place.get("country")
    destination_matched = f"{matched_name}, {matched_country}" if matched_country else matched_name

    return {
        "destination_matched": destination_matched,
        "month": month,
        "years_used": f"{start_year}-{end_year}",
        "avg_high_c": round(sum(month_highs) / len(month_highs), 1),
        "avg_low_c": round(sum(month_lows) / len(month_lows), 1),
        "avg_daily_precip_mm": round(sum(month_precip) / len(month_precip), 1),
        "sample_days": len(month_highs),
    }


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(a))


def _wikipedia_coordinates(titles: list[str]) -> dict[str, tuple[float, float]]:
    """Coordinates of all the given articles in one request, keyed by the
    title as it was asked for (Wikipedia may normalize or redirect it)."""
    response = requests.get(
        WIKIPEDIA_API,
        params={
            "action": "query", "format": "json", "formatversion": 2, "redirects": 1,
            "prop": "coordinates", "colimit": "max", "titles": "|".join(titles),
        },
        headers=WIKIPEDIA_HEADERS,
        timeout=8,
    )
    response.raise_for_status()
    query = response.json().get("query", {})
    renamed = {r["from"]: r["to"] for r in query.get("normalized", []) + query.get("redirects", [])}
    located = {
        page["title"]: (page["coordinates"][0]["lat"], page["coordinates"][0]["lon"])
        for page in query.get("pages", []) if page.get("coordinates")
    }
    result = {}
    for asked in titles:
        title = renamed.get(asked, asked)  # normalized first, then redirected
        title = renamed.get(title, title)
        if title in located:
            result[asked] = located[title]
    return result


@mcp.tool()
def locate_places(destination: str, places: list[str], days: list[int]) -> dict:
    """Find real map coordinates for the main sights in the itinerary, so the
    app can draw them on a map. Each entry in `places` must be the exact title
    of the sight's English Wikipedia article (e.g. "Tokyo National Museum",
    "Belém Tower"); skip sights that have none. `days` holds the day number of
    each place, in the same order, and `destination` is the English name (e.g.
    "Athens", not "Atina"). Pass at most 2 places per day, 60 in total."""
    if not places or len(places) != len(days):
        return {"error": "places and days must be non-empty lists of the same length."}
    wanted = [(name.replace("|", " ").strip(), day) for name, day in zip(places, days)][:MAX_PLACES]
    try:
        city = _geocode(destination)
        if city is None:
            return {"error": f"Could not find coordinates for '{destination}'."}
        located = {}
        for start in range(0, len(wanted), WIKIPEDIA_BATCH):
            located |= _wikipedia_coordinates([name for name, _ in wanted[start:start + WIKIPEDIA_BATCH]])
    except (requests.RequestException, KeyError, ValueError) as exc:
        return {"error": f"Could not look up the places: {exc}"}

    is_city = str(city.get("feature_code", "PPL")).startswith("PPL")
    limit_km = MAX_KM_FROM_CITY if is_city else MAX_KM_FROM_REGION
    found, not_found = [], []
    for name, day in wanted:
        spot = located.get(name)
        if spot and _distance_km(city["latitude"], city["longitude"], *spot) <= limit_km:
            found.append({"day": day, "name": name, "lat": round(spot[0], 5), "lon": round(spot[1], 5)})
        else:
            not_found.append(name)
    result = {"found": found, "not_found": not_found}
    too_far = [
        f"Day {a['day']}: {a['name']} and {b['name']} are {round(km)} km apart"
        for i, a in enumerate(found) for b in found[i + 1:]
        if a["day"] == b["day"]
        and (km := _distance_km(a["lat"], a["lon"], b["lat"], b["lon"])) > MAX_KM_BETWEEN_SIGHTS
    ]
    if too_far:
        result["too_far_apart"] = too_far
    return result


@mcp.tool()
def search_travel_guide(destination: str, queries: list[str], stories: list[str] | None = None) -> dict:
    """Search the destination's Wikivoyage travel guide for concrete places and
    advice: restaurants with their address, markets, bars, local transport,
    scams to avoid. `destination` is the English name of the city or region
    (e.g. "Athens", not "Atina") and `queries` holds 2 to 4 short English
    questions, such as "cheap local restaurants". Leave `stories` out; the app
    fills it in."""
    queries = [query.strip() for query in queries if query.strip()][:4]
    if not queries:
        return {"error": "queries must hold at least one question."}
    try:
        return travel_guide.search(destination, queries, stories or [], WIKIPEDIA_HEADERS)
    except travel_guide.NoGuide:
        return {"error": f"There is no guide for '{destination}'."}
    except (requests.RequestException, KeyError, ValueError, OSError) as exc:
        return {"error": f"Could not search the guide: {type(exc).__name__}"}


if __name__ == "__main__":
    mcp.run()
