import datetime

import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("travel-budget")

EXCHANGE_RATE_API = "https://api.frankfurter.dev/v1/latest"
GEOCODING_API = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_WEATHER_API = "https://archive-api.open-meteo.com/v1/archive"
CLIMATE_YEARS_BACK = 3


@mcp.tool()
def calculate_travel_budget(
    accommodation: float,
    food: float,
    transport: float,
    attractions: float,
    other: float,
    total_budget: float,
) -> dict:
    """Calculate a trip's estimated total cost and remaining budget in the user's currency."""
    costs = {
        "accommodation": accommodation,
        "food": food,
        "transport": transport,
        "attractions": attractions,
        "other": other,
    }
    if any(value < 0 for value in costs.values()) or total_budget < 0:
        return {"error": "Budget and costs must be non-negative."}
    estimated_total = round(sum(costs.values()), 2)
    remaining = round(total_budget - estimated_total, 2)
    return {
        "breakdown": costs,
        "estimated_total": estimated_total,
        "total_budget": total_budget,
        "remaining_budget": remaining,
        "within_budget": remaining >= 0,
    }


@mcp.tool()
def get_exchange_rate(amount: float, from_currency: str, to_currency: str) -> dict:
    """Convert an amount from one currency to another using live, real exchange
    rates. Use this when the traveler's budget currency differs from the local
    currency at the destination, so the plan can mention real local amounts."""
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
    """Best-effort geocoding: tries the full destination string first, then
    falls back to the part before the first comma (e.g. "Porto, Portugal"
    -> "Porto") since the free geocoder matches city/place names better than
    full "City, Country" strings."""
    candidates = [destination]
    if "," in destination:
        candidates.append(destination.split(",")[0].strip())

    for name in candidates:
        if not name:
            continue
        response = requests.get(
            GEOCODING_API,
            params={"name": name, "count": 1, "language": "en", "format": "json"},
            timeout=5,
        )
        response.raise_for_status()
        results = response.json().get("results") or []
        if results:
            return results[0]
    return None


@mcp.tool()
def get_climate_normals(destination: str, month: int) -> dict:
    """Look up REAL historical weather for a destination in a given calendar
    month (1=January .. 12=December), averaged over the last few complete
    years. Pass the month number of the traveler's departure date. This is a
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


if __name__ == "__main__":
    mcp.run()
