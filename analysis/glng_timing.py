"""Compare a fixed 10 ET quote with the original Form 4 screen, research only."""
from datetime import timedelta
from statistics import median

from finance_ai.form4_screen import ROOT, cache, clients, load, sample, stamp
from finance_ai.form4_liquidity import inspect
from finance_ai.form4_followup import paired


def compare(days, later, symbol):
    if len(days) != 5 or set(days) != set(later):
        raise ValueError("Expected five matched sessions")
    delayed = {day: dict(Entry=later[day], Exit=d["Exit"]) for day, d in days.items()}
    results = {}
    for label, panel in (("09:35", days), ("10:00", delayed)):
        costs = []
        for d in panel.values():
            entry, exit_ = d["Entry"], d["Exit"]
            if paired({"day": d}, symbol):
                costs.append(sum(inspect(p[symbol], p["SPY"])[0] / 2 for p in (entry, exit_)))
        results[label] = dict(usable=len(costs), median_half_spreads_bps=median(costs) if costs else None)
    return results


def main():
    symbol = "GLNG"
    folder = ROOT / "2026-12-24"
    days = load(folder / "GLNG.json")["days"]
    broker, market = clients()
    calendar = broker.calendar(min(days), max(days))
    later = {}
    for session in calendar:
        when = stamp(session, "open") + timedelta(minutes=30)
        day = session["date"]
        later[day] = cache(folder / f"{symbol}-{day}-1000.json",
                           lambda: sample(market, when, [symbol, "SPY"]))
        print(day, inspect(later[day][symbol], later[day]["SPY"]))
    print(compare(days, later, symbol))


if __name__ == "__main__":
    main()
