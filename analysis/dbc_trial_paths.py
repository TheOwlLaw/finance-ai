"""Historical 63-session paths beginning with a positive but lagging DBC leader."""
from statistics import mean, median

from analysis.leader_lag import calls, early, recent, read, simulate


def paths(days, bars, picks, plan, *, include_overlaps=False, eligible=None):
    step = plan["strategy"]["rebalance_sessions"]
    length = plan["evaluation_sessions"]
    fee = plan["cost_bps_each_fill"]
    if step <= 0 or length < step or days != sorted(set(days)):
        raise ValueError("Invalid calendar or horizon")
    if eligible is None:
        eligible = {day for day in days if picks[day] == ("DBC", True)}
    free = 0
    for i, entry in enumerate(days):
        if i < free or i + length > len(days) or entry not in eligible:
            continue
        window = days[i:i+length]
        schedule = {d: (picks[d][0], False) for d in window[::step]}
        base = simulate(window, bars, schedule, fee)
        alt = simulate(window, bars, {**schedule, entry: ("SPY", False)}, fee)
        first = simulate(window[:step], bars, {entry: schedule[entry]}, fee)
        yield dict(entry=entry, end=window[-1], picks=[s for s,_ in schedule.values()],
                   first_pp=100*(first["base"]["net"]-first["spy"]["net"]),
                   full_pp=100*(base["base"]["net"]-base["spy"]["net"]),
                   alternative_pp=100*(alt["base"]["net"]-base["spy"]["net"]),
                   drawdown_pct=100*base["base"]["drawdown"])
        if not include_overlaps:
            free = i + length


def summary(rows):
    if not rows:
        return dict(n=0)
    result = dict(n=len(rows), worst_drawdown_pct=min(r["drawdown_pct"] for r in rows))
    for name in ("first_pp", "full_pp", "alternative_pp"):
        gaps = [r[name] for r in rows]
        result[name] = dict(mean=round(mean(gaps),3), median=round(median(gaps),3),
                            wins=sum(g>1e-10 for g in gaps),
                            without_best=round(mean(sorted(gaps)[:-1]),3) if len(gaps)>1 else None)
    return result


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        picks = dict(calls(days, bars, strategy))
        grid = [d for d in picks if d >= "2007"]
        rows = list(paths(grid, bars, picks, plan))
        print(grid[0], grid[-1], summary(rows))
        for row in rows:
            print(row["entry"], row["end"], row["picks"],
                  *(round(row[k], 2) for k in ("first_pp","full_pp","alternative_pp","drawdown_pct")))
