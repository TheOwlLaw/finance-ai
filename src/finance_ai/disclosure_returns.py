"""On-demand research for manually imported public purchases."""
from datetime import date, timedelta
import re
from zoneinfo import ZoneInfo

from .form4_forward import clients
from .insider_experiment import daily_prices
from .leadership_forward import stamp
from .timeutils import parse_timestamp, utc_now


def cutoff(row):
    imported = parse_timestamp(row.get("imported_at"))
    if (not imported or row["action"].strip().lower() != "purchase" or
            not re.fullmatch(r"[A-Z]{1,5}(?:[.][A-Z])?", row["symbol"]) or
            row["symbol"] == "SPY"):
        return None
    return max(date.fromisoformat(row["disclosed_date"]),
               imported.astimezone(ZoneInfo("America/New_York")).date())


def compare(row):
    start = cutoff(row)
    if start is None:
        raise ValueError("Ineligible purchase")
    broker, market = clients()
    now = parse_timestamp(broker.clock()["timestamp"])
    if now is None or abs((utc_now()-now).total_seconds()) > 30:
        raise ValueError("Clock mismatch")
    sessions = broker.calendar((start+timedelta(days=1)).isoformat(),
                               (start+timedelta(days=50)).isoformat())[:21]
    days = [s["date"] for s in sessions]
    if len(days) != 21 or days != sorted(set(days)) or days[0] <= start.isoformat():
        raise ValueError("Invalid calendar")
    close = stamp(sessions[-1], "close")
    window = dict(entry=days[0], exit=days[-1])
    if now < close + timedelta(minutes=16):
        return window
    symbol = row["symbol"]
    raw = market.daily_bars_batch([symbol, "SPY"], days[0], close.isoformat())

    def growth(s):
        prices = daily_prices(raw[s])
        if sorted(prices) != days:
            raise ValueError("Incomplete prices")
        return prices[days[-1]]["c"]/prices[days[0]]["o"]

    stock = growth(symbol)*.999/1.001 - 1
    spy = growth("SPY") - 1
    return dict(window, stock=stock, spy=spy, gap_pp=100*(stock-spy))
