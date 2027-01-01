"""Fresh-start trial horizon comparison. Research only, no order simulation."""
from statistics import median
from analysis.commodity_switch import choices, first_signal
from analysis.weekly_credit import older, recent, read, decisions, signal, simulate


def stopped(days, bars, schedule, fee, floor):
    """Approximate first stop at a closing mark, comparing SPY through the same close."""
    held, units = None, 1.0
    rate = fee/10000
    for i, day in enumerate(days):
        pick = schedule.get(day, (held,))[0]
        if held != pick:
            if held:
                units *= bars[held][day]["o"] * (1-rate)
            if pick:
                units /= bars[pick][day]["o"] * (1+rate)
            held = pick
        if units * (bars[held][day]["c"] if held else 1) <= floor:
            return i+1
    return len(days)


def windows(sample, bars, rules, fee, horizon=63, interval=21, floor=.75):
    if horizon < 1 or interval < 1 or sample != sorted(set(sample)):
        raise ValueError("Invalid dates or horizon")
    for i in range(len(sample)-horizon+1):
        days = sample[i:i+horizon]
        rotation = {d: (rules[d]["rotation"], False) for d in days[::interval]}
        switch = first_signal(days, rules, interval)
        run = simulate(days, bars, rotation, fee)
        active = any(s == "DBC" for s, _ in switch.values())
        alt = simulate(days, bars, switch, fee)["base"] if active else run["spy"]
        stopped_at = {}
        if switch[days[0]][0] == "DBC":
            for name, schedule in (("rotation", rotation), ("switch", switch)):
                n = stopped(days, bars, schedule, fee, floor)
                if n < horizon:
                    result = simulate(days[:n], bars, schedule, fee)
                    stopped_at[name] = (n, result["base"]["net"] - result["spy"]["net"])
        yield dict(stopped=stopped_at, start=days[0], end=days[-1], active=active,
                   triggered=switch[days[0]][0] == "DBC",
                   rotation=run["base"]["net"], switch=alt["net"], spy=run["spy"]["net"])


def disjoint(rows):
    last = ""
    for row in rows:
        if row["start"] > last:
            yield row
            last = row["end"]


def stats(rows, name):
    excess = [100*(r[name]-r["spy"]) for r in rows]
    if not excess:
        return None
    return (sum(x > 1e-8 for x in excess), sum(abs(x) <= 1e-8 for x in excess),
            round(median(excess), 2), round(min(excess), 2))


def evaluate(loader, start, stop, plan):
    strategy = plan["strategy"]
    days, bars = loader(strategy["symbols"])
    picks = decisions(days, bars, strategy)
    rules = {days[i+1]: choices(picks[days[i+1]][0], *signal(days, bars, i))
             for i in range(126, len(days)-1)}
    sample = [d for d in rules if start <= d < stop]
    for fee in (plan["cost_bps_each_fill"], 30):
        rows = list(windows(sample, bars, rules, fee, plan["evaluation_sessions"],
                            strategy["rebalance_sessions"],
                            1-plan["strategy_loss_stop_dollars"]/plan["initial_cash_each_leg"]))
        triggers = [r for r in rows if r["triggered"]]
        separate = list(disjoint(triggers))
        for name in ("rotation", "switch"):
            hits = [r for r in triggers if name in r["stopped"]]
            print(name, "early stops", len(hits), "disjoint", sum(name in r["stopped"] for r in separate),
                  "wins after stop", sum(r["stopped"].get(name, (None, r[name]-r["spy"]))[1] > 1e-10 for r in triggers))
        print(start, stop, fee, "wins, ties, median/worst excess pp vs SPY", flush=True)
        for label, subset in [("all", rows), ("active", [r for r in rows if r["active"]]),
                              ("trigger", triggers), ("disjoint trigger", separate)]:
            print(label, len(subset), stats(subset, "rotation"), stats(subset, "switch"))
        if fee == 10:
            for r in separate:
                print(r["start"], r["end"], [round(100*r[k], 2) for k in ("rotation","switch","spy")])


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    evaluate(older, "2008", "2017", plan)
    evaluate(recent, "2017", "2027", plan)
