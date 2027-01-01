"""Stress DBC leadership by removing each common daily move in turn."""
from pathlib import Path
from statistics import mean, median
from analysis.leader_lag import early, recent, read
from analysis.dbc_context import events, nonoverlapping
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


def stress(days, bars, n):
    dates = days[-n-1:]
    if len(dates) != n+1 or sorted(set(dates)) != dates:
        raise ValueError("Incomplete lookback")
    gross = {s: series[dates[-1]]["c"]/series[dates[0]]["c"] for s,series in bars.items()}
    def margin(values):
        rival = max([(1.0, "cash")] + [(v,s) for s,v in values.items() if s != "DBC"])
        gap = 100*(values["DBC"]-rival[0])
        return (0.0 if abs(gap) < 1e-10 else gap), rival[1]
    cases = []
    for prev, day in zip(dates, dates[1:]):
        adjusted = {s: v*bars[s][prev]["c"]/bars[s][day]["c"] for s,v in gross.items()}
        gap, rival = margin(adjusted)
        cases.append((gap, day, rival))
    return margin(gross), min(cases), sum(gap <= 0 for gap,_,_ in cases)


def audit(days, bars, strategy):
    n = strategy["lookback"]
    step = strategy["rebalance_sessions"]
    positions = {d:i for i,d in enumerate(days)}
    samples = {True:[],False:[]}
    for _, start, _, moves in nonoverlapping(r for r in events(days,bars,strategy,step) if r[1]>="2007"):
        _, _, flips = stress(days[:positions[start]], bars, n)
        samples[flips == 0].append((start, moves))
    for stable, rows in samples.items():
        for cost in (10,30):
            gaps = [100*(m["DBC"]*(10000-cost)/(10000+cost)-m["SPY"]*9990/10010) for _,m in rows]
            if gaps:
                print(stable, cost, len(gaps), sum(x>0 for x in gaps),
                      round(mean(gaps),3), round(median(gaps),3))
                years = {d[:4] for d,_ in rows}
                if len(years)>1:
                    reduced = [mean(g for (d,_),g in zip(rows,gaps) if d[:4]!=y) for y in years]
                    print("omit year", round(min(reduced),3), round(max(reduced),3))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    record = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days,bars = normalize_bars(record["bars"],strategy["symbols"],"SPY")
    print(days[-1], stress(days,bars,strategy["lookback"]))
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        print(days[0],days[-1])
        audit(days,bars,strategy)
