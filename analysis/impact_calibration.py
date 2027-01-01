"""Retrospective absolute-move calibration, separate from live reaction captures."""
import sqlite3
from collections import defaultdict
from datetime import timedelta
from math import isfinite
from statistics import mean, median

from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp

MINUTE = timedelta(minutes=1)
FUNDS = ["SPY", "XLE", "XLI", "SOXX"]


def move(prices, session, offset, horizon):
    start = stamp(session, "open") + offset
    end = start + timedelta(seconds=horizon)
    if offset < timedelta() or end >= stamp(session, "close"):
        return None
    a, b = prices.get(start), prices.get(end)
    if not all(p and isfinite(p) and p > 0 for p in (a, b)):
        return None
    return abs(b / a - 1)


def evaluate(rows, sessions, prices):
    dates = [s["date"] for s in sessions]
    seen = set()
    results = defaultdict(list)
    for when, symbol, horizon, low, high in rows:
        t = parse_timestamp(when)
        day = t.date().isoformat()
        if day not in dates:
            continue
        i = dates.index(day)
        offset = t.replace(second=0, microsecond=0) + MINUTE - stamp(sessions[i], "open")
        key = day, symbol, horizon, offset
        if i < 10 or key in seen or offset < MINUTE:
            continue
        seen.add(key)
        actual = move(prices[symbol], sessions[i], offset, horizon)
        past = [move(prices[symbol], s, offset, horizon) for s in sessions[i-10:i]]
        valid = [x for x in past if x is not None]
        if actual is None or len(valid) < 8:
            continue
        results[horizon, symbol, day].append((
            abs(actual - (low + high) / 2), abs(actual - median(valid)),
            int(low <= actual <= high), actual, high-low))
    return results


def main():
    with sqlite3.connect("file:data/rapid_events.sqlite3?mode=ro", uri=True) as db:
        rows = db.execute("""
            SELECT estimated_at, symbol, i.horizon_seconds, expected_abs_move_low, expected_abs_move_high
            FROM impact_estimates i JOIN reaction_schedule r USING(event_id)
            WHERE r.horizon_seconds=-1 AND i.horizon_seconds IN (3600,14400)
            AND symbol IN (?,?,?,?) AND estimated_at >= '2026-12-13' AND estimated_at < '2026-12-29'
            ORDER BY estimated_at, i.event_id""", FUNDS).fetchall()
    broker, market = clients()
    if market.feed != "sip":
        raise ValueError("SIP required")
    sessions = broker.calendar("2026-11-23", "2026-12-28")
    data = market.adjusted_minutes_batch(FUNDS, "2026-11-23", "2026-12-28T23:59:59Z")
    prices = {}
    for symbol in FUNDS:
        prices[symbol] = {parse_timestamp(b["t"]): float(b["o"]) for b in data[symbol]}
        if len(prices[symbol]) != len(data[symbol]):
            raise ValueError("Duplicate bar")
    results = evaluate(rows, sessions, prices)
    print("seconds fund marks days midpoint_MAE_bp prior_MAE_bp coverage_pct move_bp width_bp prior_wins")
    for h, sym in sorted({k[:2] for k in results}):
        groups = [v for k, v in results.items() if k[:2] == (h, sym)]
        daily = [list(map(mean, zip(*v))) for v in groups]
        print(h, sym, sum(map(len, groups)), len(groups),
              *(round(mean(v)*scale, 2) for v, scale in zip(zip(*daily), (10000,10000,100,10000,10000))),
              sum(d[1] < d[0] for d in daily))


if __name__ == "__main__":
    main()
