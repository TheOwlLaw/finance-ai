"""Research only. Run with python -m analysis.qqq_timing."""
from collections import defaultdict
from statistics import mean, median

from analysis.leader_lag import early, recent, read
from analysis.volatility_sizing import simulate

STEP = 21


def state(days, bars, i):
    if not 64 <= i <= len(days):
        raise ValueError("Need 64 prior closes")
    def growth(s):
        return bars[s][days[i-1]]["c"] / bars[s][days[i-64]]["c"]
    return growth("QQQ") > growth("SPY"), growth("TLT") > growth("IEF")


def blocks(days, bars, offset=0):
    for i in range(64 + offset, len(days)-STEP+1, STEP):
        def realized(s):
            return bars[s][days[i+STEP-1]]["c"] / bars[s][days[i]]["o"]
        yield days[i], state(days, bars, i), realized("QQQ") > realized("SPY")


def fit(rows):
    groups = defaultdict(list)
    for _, key, win in rows:
        groups[key].append(win)
    base = mean(y for group in groups.values() for y in group)
    return base, {k: (sum(v)+10*base)/(len(v)+10) for k,v in groups.items()}


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    train, test = early(strategy["symbols"]), recent(strategy)
    days, bars = test
    assert train[0][-1] < days[0]
    base, rates = fit(blocks(*train))
    print(days[64], days[-1], base, rates)
    scores, returns = [], {10: [], 30: []}
    for offset in range(STEP):
        rows = list(blocks(days, bars, offset))
        start = 64 + offset
        window = days[start:start+STEP*len(rows)]
        predictions = [(d, rates.get(k, base), y) for d,k,y in rows]
        scores.append((mean((p-y)**2 for _,p,y in predictions),
                       mean((base-y)**2 for _,p,y in predictions)))
        schedule = {d: ("QQQ" if p > .5 else "SPY", 1.) for d,p,_ in predictions}
        for fee, results in returns.items():
            schedules = [schedule, {window[0]: ("QQQ", 1.)}, {window[0]: ("SPY", 1.)}]
            results.append([simulate(window, bars, s, fee)[0] for s in schedules])
    print("Brier rule/base", *map(median, zip(*scores)), sum(a<b for a,b in scores))
    for fee, results in returns.items():
        print(fee, "rule/QQQ/SPY", *map(median, zip(*results)),
              "wins", sum(a>b for a,b,_ in results), sum(a>c for a,_,c in results))


if __name__ == "__main__":
    main()
