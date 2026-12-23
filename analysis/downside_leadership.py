"""Exploratory quarterly downside leadership, traded at the following open."""
from statistics import median

from finance_ai.chip_leadership import panel, replay


def signal(days, prices, i):
    if not 63 <= i < len(days):
        raise ValueError("Need 63 completed returns")

    def change(symbol, j):
        bars = prices[symbol]
        return bars[days[j]]["c"] / bars[days[j-1]]["c"] - 1

    gaps = []
    for j in range(i-62, i+1):
        spy = change("SPY", j)
        if spy < 0:
            gaps.append(change("QQQ", j) - spy)
    score = sum(gaps) / len(gaps) if gaps else 0.0
    return ("QQQ" if score > 0 else "SPY"), score


def main():
    days, prices, sha = panel()
    print(sha, days[-1], signal(days, prices, len(days)-1))
    for start, end in (("2017", "2024"), ("2024", "2027"), ("2017", "2027")):
        for cost in (10, 30):
            rows = [replay(days, prices, start, end, offset, cost, selector=signal)
                    for offset in range(21)]
            print(start, end, cost, "median QQQ share", round(median(r["weight"] for r in rows), 3))
            for control in ("spy", "mix", "shifted", "qqq"):
                gaps = [r["rule"] - r[control] for r in rows]
                print(control, round(100*median(gaps), 2), sum(g > 0 for g in gaps))


if __name__ == "__main__":
    main()
