"""Score one prospective SPY-over-DBC forecast without submitting orders."""
from datetime import timedelta
from pathlib import Path

from analysis.leader_lag import signal
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest, normalize_bars
from finance_ai.timeutils import parse_timestamp, utc_now

PIN = "904604da740cca3c7e522e95b4ca55815c701062c7ca4d7fe75568f3dfb26073"


# Alpaca calendar retrieved before entry on 2026-12-23.
CALENDAR = "77d7205ac8fa057786b518e4e5eb3f25408febea4b525f3a0ee19b29030d066a"


def check():
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-23.json"))
    if digest(p) != PIN:
        raise ValueError("Forecast source changed")
    symbols = p["strategy"]["symbols"]
    days, bars = normalize_bars(p["bars"], symbols, "SPY")
    history = {s: [bars[s][d]["c"] for d in days] for s in symbols}
    if days[-1] != "2026-12-23" or signal(history, p["strategy"]) != ("DBC", True):
        raise ValueError("Signal mismatch")
    broker, market = clients()
    calendar = broker.calendar("2026-12-24", "2027-01-26")
    expected = [d["date"] for d in calendar]
    if (digest(expected) != CALENDAR
            or stamp(calendar[0],"open") != parse_timestamp(p["next_open"])):
        raise ValueError("Session mismatch")
    end = stamp(calendar[-1], "close")
    now = parse_timestamp(broker.clock()["timestamp"])
    if abs((utc_now()-now).total_seconds()) > 30:
        raise ValueError("Clock mismatch")
    if now < end + timedelta(minutes=16):
        return dict(status="pending", due=(end+timedelta(minutes=16)).isoformat())
    raw = market.daily_bars_batch(["DBC","SPY"],expected[0],end.isoformat())
    return dict(status="scored", checked=now.isoformat(), raw=raw, sessions=expected,
                **score(raw, expected))


def score(raw, expected):
    if digest(expected) != CALENDAR:
        raise ValueError("Unexpected holding window")
    dates, prices = normalize_bars(raw, ["DBC","SPY"], "SPY")
    if dates != expected:
        raise ValueError("Missing outcome prices")
    def growth(s):
        return prices[s][dates[-1]]["c"]/prices[s][dates[0]]["o"]*.999/1.001
    gap = 100*(growth("SPY")-growth("DBC"))
    return dict(spy_minus_dbc_pp=gap, correct=gap>0)


if __name__ == "__main__":
    print({k:v for k,v in check().items() if k not in ("raw","sessions")})
