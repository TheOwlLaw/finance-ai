"""Attribute relative wealth by holding and by overnight vs regular session."""
from collections import defaultdict
from math import log, log1p, isclose
from pathlib import Path

from analysis.expiry_veto import decisions, panel, read, simulate


def split(days, bars, schedule, bps):
    if not days or days[0] not in schedule:
        raise ValueError("Missing initial target")
    result = defaultdict(lambda: [0., 0., 0])
    held = None
    buys = 0
    for i, day in enumerate(days):
        def relative(start, field):
            def move(s):
                return log(bars[s][day][field] / bars[s][start[0]][start[1]]) if s else 0.
            return move(held) - move("SPY")
        if i:
            result[held or "cash"][0] += relative((days[i-1], "c"), "o")
        if day in schedule:
            pick = schedule[day][0]
            buys += int(pick is not None and pick != held)
            held = pick
        bucket = result[held or "cash"]
        bucket[1] += relative((day, "o"), "c")
        bucket[2] += 1
    rate = bps / 10000
    cost = (buys - 1) * (log1p(-rate) - log1p(rate))
    books = simulate(days, bars, schedule, bps)
    expected = log1p(books["base"]["net"]) - log1p(books["spy"]["net"])
    if not isclose(sum(a+b for a,b,_ in result.values()) + cost, expected, abs_tol=1e-10):
        raise ValueError("Return attribution failed")
    return result, cost


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    days, bars, checksum = panel(Path("research_runs/dollar-filter-v1"), strategy["symbols"])
    entries = decisions(days, bars, strategy)
    reduced = dict(strategy, symbols=[s for s in strategy["symbols"] if s != "TLT"])
    alternative = decisions(days, bars, reduced)
    print(checksum)
    for start, end in [("2017", "2023"), ("2023", "2027"), ("2017", "2027")]:
        sample = [d for d in days if start <= d < end and d in entries]
        sums = defaultdict(lambda: [0., 0., 0])
        fees = 0.
        for offset in range(21):
            schedule = {d: entries[d] for d in sample[offset::21]}
            buckets, cost = split(sample[offset:], bars, schedule, 10)
            fees += cost
            for s, values in buckets.items():
                for i, x in enumerate(values):
                    sums[s][i] += x
        for cost in (10, 30):
            gaps = []
            for offset in range(21):
                window = sample[offset:]
                original, changed = [simulate(window, bars, {d: table[d] for d in window[::21]}, cost)
                                     for table in (entries, alternative)]
                net = changed["base"]["net"]
                gaps.append((net-original["base"]["net"], net-original["spy"]["net"],
                             changed["base"]["drawdown"]-original["base"]["drawdown"]))
            print("Without TLT", start, end, cost,
                  [(sum(x>1e-10 for x in v), round(100*sorted(v)[10], 2)) for v in zip(*gaps)])
        print(sample[0], sample[-1], "fees", round(100*fees/21, 2))
        for s, (night, day, n) in sorted(sums.items(), key=lambda pair: sum(pair[1][:2])):
            print(s, round(n/21, 1), *(round(100*x/21, 2) for x in (night, day, night+day)))
        print("total", [round(100*sum(v[i] for v in sums.values())/21, 2) for i in (0, 1)])


if __name__ == "__main__":
    main()
