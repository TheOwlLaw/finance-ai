"""Exploratory SPY core with a conditional commodity switch. No broker orders."""
from statistics import median

from analysis.weekly_credit import older, recent, read, decisions, signal, simulate


def choices(pick, equity, credit):
    weak = pick == "DBC" and equity <= 0
    return {"rotation": pick, "weak": "DBC" if weak else "SPY",
            "confirmed": "DBC" if weak and credit >= 0 else "SPY"}


def compare(days, bars, rules, fee):
    for offset in range(21):
        sample = days[offset:]
        result = {}
        for key in ("rotation", "weak", "confirmed"):
            schedule = {day: (rules[day][key], False) for day in sample[::21]}
            run = simulate(sample, bars, schedule, fee)
            result[key] = run["base"]
            result["spy"] = run["spy"]
        yield result


def summary(rows, key):
    def gaps(ref, metric="net"):
        return [100*(r[key][metric] - r[ref][metric]) for r in rows]
    delta = gaps("spy")
    wins = [sum(x > 1e-8 for x in gaps(ref)) for ref in ("spy", "rotation", "weak")]
    return wins, sum(abs(x) <= 1e-8 for x in delta), [
        round(x, 2) for x in (median(delta), min(delta), median(gaps("spy", "drawdown")))]


def first_signal(days, rules, hold=21):
    """Enter on the next eligible open and reconsider after a fixed holding period."""
    if not days or hold < 1:
        raise ValueError("Invalid sample or holding period")
    locked_until = 0
    schedule = {}
    for i, day in enumerate(days):
        if i < locked_until:
            continue
        pick = rules[day]["confirmed"]
        schedule[day] = (pick, False)
        if pick == "DBC":
            locked_until = i + hold
    return schedule


def study(source, windows):
    strategy = read("config/paper_trial_v1.json")["strategy"]
    days, bars = source(strategy["symbols"])
    picks = decisions(days, bars, strategy)
    rules = {days[i+1]: choices(picks[days[i+1]][0], *signal(days, bars, i))
             for i in range(126, len(days)-1)}
    for start, stop in windows:
        sample = [d for d in rules if start <= d < stop]
        print(start, sample[0], sample[-1], "DBC days", sum(rules[d]["confirmed"] == "DBC" for d in sample))
        immediate_schedule = first_signal(sample, rules)
        print("DBC entries or renewals", [d for d, (s, _) in immediate_schedule.items() if s == "DBC"])
        for fee in (10, 30):
            rows = list(compare(sample, bars, rules, fee))
            immediate = simulate(sample, bars, immediate_schedule, fee)
            print("first trigger base/SPY net and drawdown",
                  [[round(100*immediate[k][metric], 2) for metric in ("net", "drawdown")]
                   for k in ("base", "spy")])
            print(fee, "wins vs SPY/rotation/weak, ties SPY, median/worst excess pp and drawdown gap",
                  summary(rows, "confirmed"), flush=True)


if __name__ == "__main__":
    study(older, [("2008","2017"), ("2009","2017")])
    study(recent, [("2017","2023"), ("2023","2027"), ("2017","2027")])
