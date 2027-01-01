"""Reprice DBC trial paths at synchronized entry and rotation minutes."""
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path
from statistics import mean

from analysis.dbc_trial_paths import paths, summary, calls, recent, read
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import NY, digest
from finance_ai.timeutils import parse_timestamp


def required(grid, rows, step, both=True):
    needed = {}
    for row in rows:
        start = grid.index(row["entry"])
        needed.setdefault(row["entry"], set()).add("SPY")
        for initial in (("DBC", "SPY") if both else ("DBC",)):
            held = None
            for index, target in enumerate(row["picks"]):
                if not index:
                    target = initial
                if target != held:
                    date = grid[start+step*index]
                    needed.setdefault(date, set()).update(s for s in (held, target) if s)
                    held = target
    return needed


def ratios(date, record, window):
    opening = datetime.fromisoformat(date+"T09:30").replace(tzinfo=NY)
    times = {opening+timedelta(minutes=m):m for m in window}
    result = {}
    for s, rows in record["minutes"].items():
        day, = record["daily"][s]
        base = float(day["o"])
        if parse_timestamp(day["t"]).astimezone(NY).date().isoformat() != date or not isfinite(base) or base <= 0:
            raise ValueError("Wrong daily reference")
        result[s] = {}
        for bar in rows:
            minute = times[parse_timestamp(bar["t"])]
            price = float(bar["o"])
            if minute in result[s] or not isfinite(price) or price <= 0:
                raise ValueError("Invalid minute price")
            result[s][minute] = price/base
    return result


def collect(market, folder, date, names, window):
    opening = datetime.fromisoformat(date+"T09:30").replace(tzinfo=NY)
    start = opening+timedelta(minutes=window.start)
    end = opening+timedelta(minutes=window.stop, seconds=-1)
    symbols = sorted(names)
    path = folder/(date+"-"+digest([symbols,list(window)])[:12]+".json")
    if not path.exists():
        data = dict(minutes=market.adjusted_minutes_batch(symbols,start.isoformat(),end.isoformat()),
                    daily=market.daily_bars_batch(symbols,date,date+"T23:59:59Z"))
        ratios(date, data, window)
        store(path, data)
    values = ratios(date, load(path), window)
    if set(values) != names:
        raise ValueError("Incomplete instrument set")
    return values


def reprice(bars, changes, minute):
    adjusted = {s:dict(series) for s,series in bars.items()}
    for date, names in changes.items():
        for symbol, ratios_by_minute in names.items():
            old = bars[symbol][date]
            adjusted[symbol][date] = dict(old, o=old["o"]*ratios_by_minute[minute])
    return adjusted


def run():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days, bars = recent(strategy)
    picks = dict(calls(days, bars, strategy))
    grid = list(picks)
    rows = list(paths(grid, bars, picks, plan))
    needed = required(grid, rows, strategy["rebalance_sessions"])
    window = range(plan["entry_window_start_minutes_after_open"], plan["entry_window_end_minutes_after_open"])
    folder = Path("research_runs/dbc-trial-minutes")
    folder.mkdir(exist_ok=True,parents=True)
    market = clients()[1]
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    changes = {d:collect(market,folder,d,n,window) for d,n in needed.items()}
    base = required(grid, rows, strategy["rebalance_sessions"], both=False)
    base_changes = {d:{s:changes[d][s] for s in names} for d,names in base.items()}
    complete = set(window).intersection(*(set(v) for r in base_changes.values() for v in r.values()))
    base_runs = [list(paths(grid,reprice(bars,base_changes,m),picks,plan)) for m in sorted(complete)]
    if base_runs:
        gaps = [mean(r["full_pp"] for r in group) for group in zip(*base_runs)]
        print("base only", sorted(complete), mean(gaps), mean(sorted(gaps)[:-1]), sum(g>0 for g in gaps))
    common = set(window).intersection(*(set(v) for r in changes.values() for v in r.values()))
    print("dates",len(changes),"missing",[(d,s,sorted(set(window)-set(v))) for d,r in changes.items()
                                        for s,v in r.items() if len(v)!=len(window)])
    if not common:
        raise ValueError("No complete minute")
    runs = []
    for minute in sorted(common):
        result = list(paths(grid,reprice(bars,changes,minute),picks,plan))
        runs.append(result)
        print(minute, summary(result)["full_pp"])
    averaged = [{key:mean(r[key] for r in group) for key in ("first_pp","full_pp","alternative_pp","drawdown_pct")}
                for group in zip(*runs)]
    print("mean paths",summary(averaged))
    print("worst drawdown", min(r["drawdown_pct"] for run in runs for r in run))


if __name__ == "__main__":
    run()
