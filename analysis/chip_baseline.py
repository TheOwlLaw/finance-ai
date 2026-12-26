"""Pre-alert base rates for the NVDA study. No article or outcome from Dec 22 onward."""
from pathlib import Path
from statistics import mean, median

from analysis.chip_forward import FUNDS, score
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import normalize_bars, digest

START = "2017-01-03"
END = "2026-12-21"
CACHE = Path("research_runs/chip-policy-forward-v1/baseline.json")


def history():
    if not CACHE.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        days = [d["date"] for d in broker.calendar(START, END)]
        raw = market.daily_bars_batch(FUNDS, START, END+"T23:59:59Z")
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        store(CACHE, dict(days=days, raw=raw, checksum=digest(raw)))
    data = load(CACHE)
    days, prices = normalize_bars(data["raw"], FUNDS, "SPY")
    if (days != data["days"] or days[0] != START or days[-1] != END
            or data["checksum"] != digest(data["raw"])
            or any(sorted(prices[s]) != days for s in FUNDS)):
        raise ValueError("Unexpected history")
    return days, prices


def blocks(days, prices, offset=0):
    if days != sorted(set(days)) or not 0 <= offset < 5:
        raise ValueError("Invalid schedule")
    for end in range(len(days)-offset, 4, -5):
        window = days[end-5:end]
        yield dict(first=window[0], last=window[-1], **score(window, prices, 10))


def summarize(rows):
    return dict(count=len(rows), hits=sum(r["trails_both"] for r in rows),
                rate=round(100*mean(r["trails_both"] for r in rows), 2),
                median_pp={s: round(100*median(r["excess"][s] for r in rows), 3)
                           for s in FUNDS[1:]})


def matched(days, prices, count=50):
    """Nearest prior five-session returns, one skipped session, five outcome sessions."""
    if days != sorted(set(days)) or count <= 0:
        raise ValueError("Invalid sample")

    def vector(window):
        return score(window, prices, 10)["returns"]

    target = vector(days[-5:])
    candidates = []
    for i in range(5, len(days)-10):
        prior = vector(days[i-5:i])
        distance = sum((prior[s] - target[s])**2 for s in FUNDS)
        candidates.append((distance, i))
    chosen = []
    for _, i in sorted(candidates):
        if all(abs(i-j) >= 11 for j in chosen):
            chosen.append(i)
            if len(chosen) == count:
                return [dict(first=days[j+1], last=days[j+5],
                             **score(days[j+1:j+6], prices, 10)) for j in chosen]
    raise ValueError("Too little disjoint history")


if __name__ == "__main__":
    days, prices = history()
    print("matched", summarize(matched(days, prices)))
    for offset in range(5):
        rows = list(blocks(days, prices, offset))
        print(offset, summarize(rows))
        if not offset:
            print("last 50", summarize(rows[:50]))
            print("latest", rows[0])
