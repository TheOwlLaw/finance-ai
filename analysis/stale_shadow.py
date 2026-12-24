"""Counterfactual only. Never score a rejected thesis as an issued forecast."""
from collections import Counter
from contextlib import closing
from datetime import timedelta
from math import isfinite
import sqlite3

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp, utc_now


def windows(rows, sessions, now):
    counts = Counter()
    seen, occupied, eligible = set(), {}, []
    for event, ticker, side, created, expires, horizon in rows:
        start, stop = parse_timestamp(created), parse_timestamp(expires)
        if side not in ("buy","sell") or horizon != 3600 or stop-start != timedelta(hours=1):
            counts["unsupported"] += 1
            continue
        key = event, ticker, side, start
        if key in seen:
            counts["duplicate"] += 1
            continue
        seen.add(key)
        day = sessions.get(start.astimezone(NY).date().isoformat())
        if not day or start < stamp(day,"open") or stop > stamp(day,"close"):
            counts["outside_session"] += 1
            continue
        if ticker in occupied and start < occupied[ticker]:
            counts["overlap"] += 1
            continue
        occupied[ticker] = stop
        if stop+timedelta(minutes=16) > now:
            counts["pending"] += 1
            continue
        first = start.replace(second=0,microsecond=0) + timedelta(minutes=1)
        last = stop.replace(second=0,microsecond=0) - timedelta(minutes=1)
        eligible.append((ticker,side,first,last))
        counts["eligible"] += 1
    return counts, eligible


def score(ticker, side, first, last, bars):
    def move(symbol):
        rows = bars[symbol]
        stamps = [parse_timestamp(r["t"]) for r in rows]
        if stamps != [first+timedelta(minutes=i) for i in range(59)] or stamps[-1] != last:
            raise ValueError("Missing or misaligned prices")
        a,b = rows[0]["o"],rows[-1]["c"]
        if not all(isfinite(p) and p>0 for p in (a,b)):
            raise ValueError("Invalid price")
        return 100*(b/a-1)
    stock, spy = move(ticker), move("SPY")
    signed = (stock-spy)*(1 if side=="buy" else -1)
    return dict(stock_pp=stock, spy_pp=spy, signed_gap_pp=signed, after_20bp_pp=signed-.2)


def main():
    path = Settings.from_env().database_path
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT s.event_id,s.symbol,s.proposed_side,s.created_at,
                             t.expires_at,t.horizon_seconds FROM shadow_signals s
                             JOIN research_theses t ON s.thesis_id=t.id
                             WHERE s.hypothetical=1 AND s.failed_gate='freshness'
                             ORDER BY julianday(s.created_at),s.id""").fetchall()
    if not rows:
        return
    broker, market = clients()
    dates = [parse_timestamp(r[3]).astimezone(NY).date().isoformat() for r in rows]
    sessions = {d["date"]:d for d in broker.calendar(min(dates),max(dates))}
    counts, eligible = windows(rows,sessions,utc_now())
    print(len(rows),dict(counts))
    for ticker,side,first,last in eligible:
        raw = market.adjusted_minutes_batch([ticker,"SPY"],first.isoformat(),last.isoformat())
        print(ticker,side,first.isoformat(),score(ticker,side,first,last,raw))


if __name__ == "__main__":
    main()
