"""The cheapest return flight other travelers recently found for a trip (Aviasales Data API).
Needs TRAVELPAYOUTS_TOKEN; without it the plan works with the model's own estimate."""
import datetime
import logging
import os

import requests

logger = logging.getLogger(__name__)

CITY_API = "https://autocomplete.travelpayouts.com/places2"
PRICE_API = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
TICKET_SITE = "https://www.aviasales.com"
TIMEOUT_S = 6


def _city_code(name: str) -> str | None:
    response = requests.get(
        CITY_API, params={"term": name.split(",")[0].strip(), "locale": "tr", "types[]": "city"}, timeout=TIMEOUT_S,
    )
    response.raise_for_status()
    cities = response.json()
    return cities[0]["code"] if cities else None


def cheapest_return(origin: str, destination: str, start: datetime.date | None, end: datetime.date | None,
                    currency: str) -> dict | None:
    """Price per person, dates and link of the cheapest return flight: on the exact dates,
    or else in the same month. None when there is nothing to go by."""
    token = os.getenv("TRAVELPAYOUTS_TOKEN")
    if not (token and origin and start and end):
        return None
    try:
        from_code, to_code = _city_code(origin), _city_code(destination)
        if not from_code or not to_code or from_code == to_code:
            return None
        for date_format in ("%Y-%m-%d", "%Y-%m"):
            response = requests.get(PRICE_API, params={
                "origin": from_code, "destination": to_code, "one_way": "false", "sorting": "price", "limit": 1,
                "departure_at": start.strftime(date_format), "return_at": end.strftime(date_format),
                "currency": currency.lower(),
            }, headers={"X-Access-Token": token}, timeout=TIMEOUT_S)
            response.raise_for_status()
            found = response.json()
            if found.get("data") and found.get("currency", currency).lower() == currency.lower():
                ticket = found["data"][0]
                marker = os.getenv("TRAVELPAYOUTS_MARKER")
                link = TICKET_SITE + ticket["link"]
                if marker:
                    link += ("&" if "?" in link else "?") + f"marker={marker}"
                return {
                    "price": round(ticket["price"]), "currency": currency, "url": link,
                    "depart": ticket["departure_at"][:10], "return": ticket["return_at"][:10],
                }
    except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
        logger.warning("Could not look up ticket prices: %s", type(exc).__name__)
    return None
