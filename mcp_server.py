import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("travel-budget")

EXCHANGE_RATE_API = "https://api.frankfurter.dev/v1/latest"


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


if __name__ == "__main__":
    mcp.run()
