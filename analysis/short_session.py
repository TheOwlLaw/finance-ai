"""Matched short-session DBC/SPY entry diagnostics. No orders."""
from datetime import datetime, timedelta
from statistics import median

from finance_ai.opening_quotes import NY, paired, quotes, sample
from finance_ai.form4_screen import cache

from analysis.dbc_quotes import ROOT, capture, clients, read


def pairs(calendar):
    dates = [s["date"] for s in calendar]
    if dates != sorted(set(dates)) or any(s["open"] != "09:30" for s in calendar):
        raise ValueError("Unexpected calendar")
    return [(prev["date"], day["date"]) for prev, day in zip(calendar, calendar[1:])
            if day["close"] == "13:00" and prev["close"] == "16:00"]


def first(fetch):
    for minute in range(35, 45):
        row = fetch(minute)
        if "quotes" in row:
            q = row["quotes"]["DBC"]
            return minute, round(10000 * (q["ask"] - q["bid"]) / q["mid"], 3)
    return None, None


def quote_status(market, day, plan):
    start = datetime.fromisoformat(day + "T09:35").replace(tzinfo=NY)
    end = start + timedelta(minutes=10)
    times = [start + timedelta(seconds=i) for i in range(600)]
    since = start - timedelta(seconds=plan["max_quote_age_seconds"])
    legs = []
    for symbol in ("DBC", "SPY"):
        path = ROOT / f"iex-{day}-{symbol}.json"
        data = cache(path, lambda: dict(start=since.isoformat(), end=end.isoformat(),
                                        rows=list(quotes(market, symbol, since, end))))
        if data["start"] != since.isoformat() or data["end"] != end.isoformat():
            raise ValueError("Cached window mismatch")
        legs.append(sample(data["rows"], times, symbol, plan)["status"])
    return legs


def replay(market, day, plan):
    return paired(*quote_status(market, day, plan))["both_twice"]


def main():
    plan = read("config/paper_trial_v1.json")
    broker, market = clients()
    if market.feed != "sip" or (plan["entry_window_start_minutes_after_open"],
                                plan["entry_window_end_minutes_after_open"]) != (5, 15):
        raise ValueError("Unexpected entry policy")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    ROOT.mkdir(exist_ok=True, parents=True)
    groups = {"full": [], "short": []}
    for pair in pairs(broker.calendar("2023-01-01", "2026-12-23")):
        for label, day in zip(groups, pair):
            result = first(lambda minute: capture(market, day, minute, limits))
            result += (replay(market, day, plan),)
            groups[label].append(result)
            print(day, label, result, flush=True)
    for label, rows in groups.items():
        spreads = [s for _, s, _ in rows if s is not None]
        counts = [r[2] for r in rows]
        print(label, "IEX median repeat passes of 595", median(counts), "min", min(counts))
        print(label, "first minute", sum(m == 35 for m, _, _ in rows),
              "eligible", len(spreads), "of", len(rows),
              "median DBC spread bp", median(spreads) if spreads else None)


if __name__ == "__main__":
    main()
