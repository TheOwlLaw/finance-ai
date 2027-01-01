"""Calendar attribution and daily closing drawdowns of the majority-switch replay."""
import json
from math import isclose, prod
from pathlib import Path
from statistics import median

from analysis.momentum_anchor import history, replay, schedule


def curve(days, bars, targets, cost):
    units, held = 1., None
    values = []
    for day in days:
        target = targets.get(day, held)
        if target != held:
            if held:
                units *= bars[held][day]["o"] * (1-cost)
            units /= bars[target][day]["o"] * (1+cost)
            held = target
        values.append(units * bars[held][day]["c"])
    values[-1] *= 1-cost
    return values


def drawdown(values):
    peak, worst = 1., 0.
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return worst


def attribute(days, values):
    previous = 1.
    factors = {}
    for day, value in zip(days, values, strict=True):
        year = day[:4]
        factors[year] = factors.get(year, 1.) * value / previous
        previous = value
    return factors


def compare(days, bars, rows, cost):
    sample = days[days.index(rows[0][0]):]
    switch = curve(sample, bars, {r[0]:r[3] for r in rows}, cost)
    spy = curve(sample, bars, {sample[0]:"SPY"}, cost)
    ref = replay(rows, bars, sample[-1], cost)
    if not all(isclose(a,b) for a,b in zip((switch[-1],spy[-1]),ref[-2:])):
        raise ValueError("Terminal values differ from original replay")
    a, b = attribute(sample, switch), attribute(sample, spy)
    return drawdown(switch), drawdown(spy), {y:a[y]/b[y] for y in a}


def main():
    strategy = json.loads(Path("config/paper_trial_v1.json").read_bytes())["strategy"]
    days, bars = history(strategy)
    rows = [r for r in schedule(days, bars, strategy) if r[0] >= "2018"]
    for cost in (.001, .005):
        runs = [compare(days, bars, rows[i::21], cost) for i in range(21)]
        print(cost, "median drawdowns", [round(100*median(r[i] for r in runs), 2) for i in (0,1)],
              "shallower", sum(a>b+1e-10 for a,b,_ in runs))
        for exclude in [None, *runs[0][2]]:
            relative = [prod(v for y,v in factors.items() if y != exclude)-1 for _,_,factors in runs]
            print("omit", exclude, "wins", sum(x>1e-10 for x in relative),
                  "median relative %", round(100*median(relative), 2))


if __name__ == "__main__":
    main()
