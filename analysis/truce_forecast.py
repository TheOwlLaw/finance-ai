"""One exploratory forecast, fixed before the Dec 24 open. No orders."""
from datetime import timedelta

from finance_ai.form4_forward import clients
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp, utc_now

DAY = "2026-12-24"
SYMBOLS = ("FXI", "SPY")


def score(raw):
    returns = {}
    for symbol in SYMBOLS:
        prices = daily_prices(raw[symbol])
        if set(prices) != {DAY}:
            raise ValueError("Expected one bar for the registered session")
        bar = prices[DAY]
        returns[symbol] = 100 * (bar["c"] / bar["o"] - 1)
    net = returns["FXI"] - returns["SPY"] - 0.10
    return dict(gross_pct=returns, net_excess_pp=net, beat=net > 1e-10)


def check():
    broker, market = clients()
    day, = broker.calendar(DAY, DAY)
    now = parse_timestamp(broker.clock()["timestamp"])
    if day["date"] != DAY or abs((utc_now() - now).total_seconds()) > 30:
        raise ValueError("Calendar or clock mismatch")
    close = stamp(day, "close")
    due = close + timedelta(minutes=16)
    if now < due:
        return dict(status="pending", due=due.isoformat())
    raw = market.daily_bars_batch(SYMBOLS, DAY, close.isoformat())
    return dict(status="scored", checked=now.isoformat(), raw=raw, **score(raw))


if __name__ == "__main__":
    print({k:v for k,v in check().items() if k != "raw"})
