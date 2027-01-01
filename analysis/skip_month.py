"""Compare 126-session rotation with the same start and a 21-session skip."""
from datetime import timedelta
import argparse
import json
from pathlib import Path
from statistics import median

from analysis.early_cycles import history
from analysis.expiry_veto import simulate
from finance_ai.breadth_credit import load_panel
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp, utc_now
from finance_ai.strategy_experiment import choose_target, normalize_bars


def choices(days, bars, strategy):
    if strategy["lookback"] != 126 or len(days) != 127 or sorted(set(days)) != days:
        raise ValueError("Expected 127 aligned sessions")
    prices = {s: [bars[s][day]["c"] for day in days] for s in strategy["symbols"]}
    earlier = {s: p[:-21] for s, p in prices.items()}
    return choose_target(prices, strategy), choose_target(earlier, dict(strategy, lookback=105))


def latest(strategy):
    broker, market = clients()
    clock = broker.clock()
    now = parse_timestamp(clock["timestamp"])
    if abs((utc_now() - now).total_seconds()) > 30 or clock["is_open"] or market.feed != "sip":
        raise ValueError("Expected a verified closed market and SIP feed")
    opening = parse_timestamp(clock["next_open"])
    check = json.loads(Path(opening.strftime("logs/entry-%Y%m%d.log")).read_text(
        encoding="utf-8-sig").splitlines()[-1])
    calendar = broker.calendar((opening.date()-timedelta(days=260)).isoformat(), opening.date().isoformat())
    dates = [row["date"] for row in calendar[-128:-1]]
    close = stamp(calendar[-2], "close")
    if (stamp(calendar[-1], "open") != opening or close + timedelta(minutes=16) > now
            or parse_timestamp(check["next_open"]) != opening or check["status"] != "preflight_passed"):
        raise ValueError("No matching settled preflight")
    symbols = strategy["symbols"]
    raw = market.daily_bars_batch(symbols, dates[0], close.isoformat())
    days, bars = normalize_bars(raw, symbols, "SPY")
    current, skipped = choices(days, bars, strategy)
    if days != dates or days[-1] != check["signal_session"] or current != check["target"]:
        raise ValueError("Signal mismatch")
    print(days[-127], days[-22], days[-1], current, skipped)
    for s in sorted({current, skipped, "SPY"} - {None}):
        a, b, c = [bars[s][d]["c"] for d in (days[-127], days[-22], days[-1])]
        print(s, [round(100*r, 2) for r in (b/a-1, c/b-1, c/a-1)])


def compare(days, bars, calls, fee):
    if len(days) < 41:
        raise ValueError("Incomplete offsets")
    changes, excess = [], []
    for offset in range(21):
        window = days[offset:offset + 21*((len(days)-offset)//21)]
        base, skip = [simulate(window, bars, {d: (calls[d][i], False) for d in window[::21]}, fee)
                      for i in (0, 1)]
        changes.append(skip["base"]["net"] - base["base"]["net"])
        excess.append(skip["base"]["net"] - base["spy"]["net"])
    return [(round(100*median(v), 2), sum(x > 0 for x in v)) for v in (changes, excess)]


def main():
    _, _, _, strategy, days, bars, _ = load_panel()
    parser = argparse.ArgumentParser()
    parser.add_argument("--latest", action="store_true")
    if parser.parse_args().latest:
        latest(strategy)
    for (grid, prices), periods in [(history(strategy["symbols"]), [(2007, 2017)]),
                                     ((days, bars), [(2017, 2024), (2024, 2027)])]:
        calls = {grid[i]: choices(grid[i-127:i], prices, strategy) for i in range(127, len(grid))}
        for start, end in periods:
            dates = [d for d in grid if str(start) <= d < str(end)]
            for fee in (10, 30):
                print(dates[0], dates[-1], fee, compare(dates, prices, calls, fee))


if __name__ == "__main__":
    main()
