"""Replay the first jointly eligible minute across the filing study groups."""
from datetime import datetime, timedelta
from collections import Counter
from finance_ai.timeutils import parse_timestamp
from analysis.owner_quotes import GROUPS, NAMES, NY, clients, snapshot, report, inspect


def summarize(samples):
    if len(samples) != 10 or any(set(q) != set(NAMES + ["SPY"]) for q in samples):
        raise ValueError("Incomplete sample grid")
    groups = {}
    passes = Counter()
    for offset, quotes in enumerate(samples):
        for symbol in NAMES + ["SPY"]:
            if inspect(quotes[symbol], quotes["SPY"])[1]:
                passes[symbol] += 1
        for key, row in report(quotes).items():
            if not row["failed"]:
                groups.setdefault(key, []).append(35 + offset)
    return groups, passes


def first_asks(samples, opening):
    for i, point in enumerate(samples):
        when = opening+timedelta(minutes=i+5)
        for q in point.values():
            if "error" not in q and not 0 < (when-parse_timestamp(q["time"])).total_seconds() <= 15:
                raise ValueError("Quote outside sample")
    groups, passes = summarize(samples)
    entries = {}
    for stocks, refs in GROUPS:
        key = refs[0]
        if key not in groups:
            continue
        minute = groups[key][0]
        q = samples[minute-35]
        entry = {"minute":minute, "eligible_count":len(groups[key])}
        if all("error" not in samples[0][s] for s in (*stocks,"SPY")):
            def change(s):
                return q[s]["ask"]/samples[0][s]["ask"]-1
            delta = sum(change(s) for s in stocks)/len(stocks)-change("SPY")
            entry["relative_ask_change_bp"] = round(10000*delta,2)
        entries[key] = entry
    return entries, passes


def main():
    broker, market = clients()
    days = broker.calendar("2026-12-14", "2026-12-18")
    if [d["date"] for d in days] != [f"2026-12-{i}" for i in range(14, 19)]:
        raise ValueError("Unexpected sessions")
    totals = Counter()
    for d in days:
        opening = datetime.fromisoformat(d["date"]+"T"+d["open"]).replace(tzinfo=NY)
        samples = [snapshot(market, opening+timedelta(minutes=i)) for i in range(5,15)]
        groups, passes = first_asks(samples, opening)
        totals.update(passes)
        print(d["date"], groups, {s: passes[s] for s in NAMES}, flush=True)
    print("Total", totals)


if __name__ == "__main__":
    main()
