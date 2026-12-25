"""Update the exchange rate in data/market.json, so launch prices can be shown in local money.

    python -m scraper.rates
"""

from datetime import datetime, timezone

from advisor.data import DATA_DIR, Market, read_json, write_json
from scraper.web import Fetcher

URL = "https://open.er-api.com/v6/latest/USD"
MAX_CHANGE = 0.25  # a jump bigger than this in one update is more likely an error


def read_rate(data: dict, market: Market) -> Market:
    """The market with a new rate, or ValueError when the answer makes no sense."""
    rate = (data.get("rates") or {}).get(market.currency)
    if data.get("result") != "success" or not isinstance(rate, (int, float)) or rate <= 0:
        raise ValueError(f"no rate for {market.currency}")
    if market.rate_date and abs(rate / market.usd_rate - 1) > MAX_CHANGE:
        raise ValueError(f"the rate jumped from {market.usd_rate:g} to {rate:g}, check it by hand")
    day = datetime.fromtimestamp(data["time_last_update_unix"], timezone.utc).date()
    return market.model_copy(update={"usd_rate": rate, "rate_date": day})


def main() -> None:
    market = Market(**read_json(DATA_DIR / "market.json", {}))
    try:
        market = read_rate(Fetcher().get(URL).json(), market)
    except ValueError as error:
        print(f"Exchange rate not updated: {error}")
        return
    write_json(DATA_DIR / "market.json", market.model_dump(mode="json"))
    print(f"1 USD = {market.usd_rate:g} {market.currency} ({market.rate_date})")


if __name__ == "__main__":
    main()
