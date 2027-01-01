"""Historical base rates for the frozen SOXX forecast, grouped by trading hours."""
from statistics import median
from math import isfinite

from analysis.sector_event import CALL, PIN, digest, load
from finance_ai.chip_leadership import clients, panel


def sample(days, prices, calendar):
    if (days != sorted(set(days)) or [r["date"] for r in calendar] != days or
            any(r["open"] != "09:30" or r["close"] not in ("13:00", "16:00") for r in calendar)):
        raise ValueError("Inconsistent regular sessions")
    def move(symbol, day):
        bar = prices[symbol][day]
        if not all(isfinite(bar[k]) and bar[k] > 0 for k in ("o", "c")):
            raise ValueError("Invalid price")
        return bar["c"]/bar["o"] - 1
    gaps = [100*abs(move("SOXX", day)-move("SPY", day)) for day in days]
    # At the decision time the preceding session had not yet closed.
    return [dict(day=days[i], short=calendar[i]["close"] == "13:00",
                 gap=gaps[i], baseline=median(gaps[i-21:i-1]))
            for i in range(21, len(days))]


def summarize(rows, threshold):
    return dict(sessions=len(rows), median_pp=round(median(r["gap"] for r in rows), 4),
                above_fixed=sum(r["gap"] > threshold for r in rows),
                above_rolling=sum(r["gap"] > r["baseline"] for r in rows))


def main():
    call = load(CALL)
    if digest(call) != PIN:
        raise ValueError("Forecast changed")
    days, prices, sha = panel()
    if days[-1] >= call["day"]["date"]:
        raise ValueError("Post-forecast observations")
    broker, _ = clients()
    calendar = broker.calendar(days[0], days[-1])
    rows = sample(days, prices, calendar)
    print(sha, digest(calendar))
    for label, group in (
        ("full", [r for r in rows if not r["short"]]),
        ("short", [r for r in rows if r["short"]]),
        ("Dec 24", [r for r in rows if r["short"] and r["day"].endswith("-12-24")]),
    ):
        print(label, summarize(group, call["median_pp"]))
    print("Short sessions exceeding fixed threshold",
          [r["day"] for r in rows if r["short"] and r["gap"] > call["median_pp"]])


if __name__ == "__main__":
    main()
