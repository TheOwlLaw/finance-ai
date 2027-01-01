"""First entry timing sensitivity on disjoint selector trials, ending at the latest close."""
from pathlib import Path
from statistics import median, mean
from time import sleep
import sys
from analysis.dbc_trial_minutes import collect, reprice, clients
from analysis.selector_horizon import BLOCKS, calls, orders, panel, read, simulate, votes


def starts(size, step=21, length=63):
    return list(reversed(range(size-length, BLOCKS*step+step-2, -length)))


def gaps(days, bars, schedule, fee):
    books = simulate(days,bars,schedule,fee)
    qqq = simulate(days,bars,{days[0]:("QQQ",False)},fee)["base"]
    return [100*(books["base"]["net"]-other["net"]) for other in (books["spy"],qqq)]


def required(schedule, rotations):
    first = min(schedule)
    needed = {first:{"SPY","QQQ"}}
    held = None
    for day in sorted(schedule):
        target = schedule[day][0]
        if target != held and (day == first or rotations):
            needed.setdefault(day,set()).update(s for s in (held,target) if s)
        held = target
    return needed


def run(rotations=False):
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days,bars = panel(strategy["symbols"])
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d >= "2007"]
    fee = plan["cost_bps_each_fill"]
    daily = dict(votes(grid,bars,picks,21,fee))
    market = clients()[1]
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    folder = Path("research_runs/selector-entry-v1")
    folder.mkdir(parents=True,exist_ok=True)
    window = range(5,15)
    rows = {m:[] for m in window}
    indices = starts(len(grid))
    print(len(indices),grid[indices[0]],grid[-1])
    for i in indices:
        trial = grid[i:i+63]
        schedule = orders(grid,picks,daily,i,63,21)
        changes = {}
        for day,names in required(schedule,rotations).items():
            if not list(folder.glob(day+"-*.json")):
                sleep(1)
            changes[day] = collect(market,folder,day,names,window)
        base = gaps(trial,bars,schedule,fee)
        for m in window:
            if all(m in prices for mapping in changes.values() for prices in mapping.values()):
                delayed = reprice(bars,changes,m)
                rows[m].append((base,gaps(trial,delayed,schedule,fee)))
    for m,pairs in rows.items():
        for k,symbol in enumerate(("SPY","QQQ")):
            diff = [100*(b[k]-a[k]) for a,b in pairs]
            print(m,symbol,len(pairs),sum(a[k]>1e-9 for a,b in pairs),sum(b[k]>1e-9 for a,b in pairs),
                  sum((a[k]>1e-9)!=(b[k]>1e-9) for a,b in pairs),
                  *[round(x,3) for x in (mean(diff),median(map(abs,diff)),max(map(abs,diff)))])


if __name__ == "__main__":
    run("--rotations" in sys.argv)
