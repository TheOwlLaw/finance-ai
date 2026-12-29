"""Opening DBC allocation vs SPY, from next open to first rebalance open."""
from statistics import mean, median

from analysis.dbc_context import events
from analysis.dbc_start_bounds import bounds, matches
from analysis.leader_lag import early, recent, read


def windows(days, bars, strategy):
    step = strategy["rebalance_sessions"]
    pos = {day: i for i, day in enumerate(days)}
    for _, start, exit_day, moves in events(days, bars, strategy, step):
        if start < "2007":
            continue
        # End is inclusive for bounds. A new hold may start at the exit open.
        yield dict(entry=start, end=days[pos[exit_day]-1], exit_day=exit_day,
                   match=matches(days, bars, pos[start], "DBC", step), moves=moves)


def gap(row, cost):
    if not 0 <= cost < 10000:
        raise ValueError("Invalid fill cost")
    m = row["moves"]
    return 100*(m["DBC"]*(10000-cost)/(10000+cost) - m["SPY"]*9990/10010)


def first(rows):
    until = ""
    for row in rows:
        if row["entry"] >= until:
            yield row
            until = row["exit_day"]


def describe(rows, cost):
    values = [gap(row, cost) for row in rows]
    if not values:
        return dict(n=0)
    return dict(n=len(values), wins=sum(x > 1e-10 for x in values),
                mean_pp=round(mean(values), 3), median_pp=round(median(values), 3),
                worst_pp=round(min(values), 3),
                without_best=round(mean(sorted(values)[:-1]), 3) if len(values)>1 else None)


def timed(rows, changes, minute, exit_minute=None):
    if exit_minute is None:
        exit_minute = minute
    for row in rows:
        moves = {s: gross * changes[row["exit_day"]][s][exit_minute] / changes[row["entry"]][s][minute]
                 for s, gross in row["moves"].items()}
        yield dict(row, moves=moves)


def minute_check(plan):
    from pathlib import Path
    from analysis.dbc_trial_minutes import clients, collect
    strategy = plan["strategy"]
    days, bars = recent(strategy)
    rows = list(first(r for r in windows(days, bars, strategy) if r["match"]))
    window = range(plan["entry_window_start_minutes_after_open"], plan["entry_window_end_minutes_after_open"])
    folder = Path("research_runs/dbc-trial-minutes")
    folder.mkdir(exist_ok=True, parents=True)
    market = clients()[1]
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    dates = sorted({r[k] for r in rows for k in ("entry", "exit_day")})
    changes = {d: collect(market, folder, d, {"DBC", "SPY"}, window) for d in dates}
    complete = set(window).intersection(*(set(v) for r in changes.values() for v in r.values()))
    print("Complete offsets", sorted(complete), "of", len(window))
    for minute in sorted(complete):
        print(minute, describe(timed(rows, changes, minute), 10))
    if not complete:
        raise ValueError("No common execution minute")

    for fee in (10, 30):
        results = [describe(timed(rows, changes, a, b), fee) for a in complete for b in complete]
        print("All complete entry/exit combinations", fee,
              min(r["mean_pp"] for r in results), max(r["mean_pp"] for r in results))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        all_rows = list(windows(days, bars, strategy))
        selected = [r for r in all_rows if r["match"]]
        print(days[0], days[-1], len(selected), "matching dates")
        for fee in (10, 30):
            print(fee, describe(first(selected), fee), bounds(selected, lambda r: gap(r, fee)))
        common = list(first(all_rows))
        for flag in (True, False):
            print("Common schedule", flag, describe([r for r in common if r["match"] == flag], 10))
        print([(r["entry"], round(gap(r, 10), 2)) for r in first(selected)])
    import sys
    if "--minutes" in sys.argv:
        minute_check(read("config/paper_trial_v1.json"))
