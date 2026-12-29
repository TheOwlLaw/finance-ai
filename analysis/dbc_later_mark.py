"""Search for a later same-session mark, never an out-of-window order."""
from datetime import datetime, timedelta

from analysis.dbc_opening_marks import mark
from analysis.dbc_opening_quotes import (AlpacaMarketData, NY, Settings, collect, first,
                                         history, paired, read, recent, sample, windows)


def phase_hits(offsets, interval):
    if interval <= 0:
        raise ValueError("Polling interval must be positive")
    return len({offset % interval for offset in offsets})


def later(market, start, close, plan):
    age = plan["max_quote_age_seconds"]
    while start < close:
        seconds = min(600, int((close-start).total_seconds()))
        if seconds < 1:
            break
        dbc = collect(market, start, seconds, age, "DBC", separate_window=True)
        # Fetch the much larger SPY tape only if a paired mark is possible.
        if any(not isinstance(v, str) for v in sample(dbc, start, seconds, age, plan["max_spread_bps"])):
            spy = collect(market, start, seconds, age, "SPY", separate_window=True)
            pairs, _ = paired({"DBC": dbc, "SPY": spy}, start, seconds, plan)
            if pairs:
                offset = min(pairs)
                return start+timedelta(seconds=offset), pairs[offset], pairs
        start += timedelta(seconds=seconds)
    return None


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    rows = list(first(r for r in windows(*recent(strategy), strategy) if r["match"]))
    row, = [r for r in rows if r["exit_day"] == "2022-05-05"]
    raw, pairs = history(plan, rows)
    end = row["exit_day"]
    if pairs[end] or not pairs[row["entry"]]:
        raise ValueError("Expected an observed entry and missing opening mark")
    cfg = Settings.from_env()
    market = AlpacaMarketData(cfg.alpaca_api_key, cfg.alpaca_secret_key, "iex")
    opened = datetime.fromisoformat(end+"T09:30").replace(tzinfo=NY)
    result = later(market, opened+timedelta(minutes=plan["entry_window_end_minutes_after_open"]),
                   opened.replace(hour=16, minute=0), plan)
    if result:
        stamp, quotes, block = result
        print(stamp, mark(plan, row, raw, {**pairs, end: {0: quotes}}))
        gaps = [mark(plan, row, raw, {**pairs, end: {0: pair}}) for pair in block.values()]
        print("First qualifying block", len(block), min(gaps), max(gaps))
        for interval in (60, 87, 159):
            print(interval, phase_hits(block, interval))
    else:
        print("No later qualifying mark")
