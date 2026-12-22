import datetime
import math
from urllib.parse import quote, urlencode


def google_flights_link(origin: str, destination: str, depart_date: datetime.date,
                         return_date: datetime.date, travelers: int = 1) -> str:
    query = (
        f"Flights to {destination} from {origin} "
        f"on {depart_date.isoformat()} through {return_date.isoformat()}"
    )
    if travelers > 1:
        query += f" for {travelers} adults"
    return "https://www.google.com/travel/flights?q=" + quote(query)


def booking_hotels_link(destination: str, check_in: datetime.date, check_out: datetime.date,
                         travelers: int = 1) -> str:
    city = destination.split(",")[0].strip()
    params = {
        "ss": city,
        "checkin": check_in.isoformat(),
        "checkout": check_out.isoformat(),
        "group_adults": str(travelers),
        "no_rooms": str(math.ceil(travelers / 2)),
    }
    return "https://www.booking.com/searchresults.html?" + urlencode(params)


def map_link(places: list[str], city: str) -> str:
    """Google Maps with one place, or with a route through several in order."""
    stops = [f"{place}, {city}" for place in places]
    if len(stops) == 1:
        return "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": stops[0]})
    params = {"api": 1, "origin": stops[0], "destination": stops[-1]}
    if stops[1:-1]:
        params["waypoints"] = "|".join(stops[1:-1])
    return "https://www.google.com/maps/dir/?" + urlencode(params)
