"""Test whether divergent equal-weight returns warrant reducing QQQ exposure."""
from pathlib import Path
from statistics import median
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.leadership_rotation import FUNDS, replay
from finance_ai.strategy_experiment import normalize_bars

CACHE = Path("research_runs/breadth-divergence-20261228.json")


def data():
    start, end = "2016-01-04", "2026-12-28"
    if not CACHE.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        expected = [r["date"] for r in broker.calendar(start,end)]
        raw = market.daily_bars_batch(FUNDS,start,end+"T23:59:59Z")
    else:
        record = load(CACHE)
        raw, expected = record["bars"], record["days"]
    days, prices = normalize_bars(raw,FUNDS,"SPY")
    if (days != expected or days[0]!=start or days[-1]!=end or
            any(sorted(prices[s])!=days for s in FUNDS)):
        raise ValueError("Mismatched sessions")
    if not CACHE.exists():
        store(CACHE,dict(days=days,bars=raw))
    return days,prices


def signal(prices,days,i):
    if not 21 <= i < len(days):
        raise ValueError("Need 22 completed closes")
    moves = {s:prices[s][days[i]]["c"]/prices[s][days[i-21]]["c"]-1 for s in ("SPY","RSP")}
    return ("SPY" if moves["SPY"]>0>moves["RSP"] else "QQQ"),moves


def passive(prices,days,i):
    return "QQQ",None


def compare(days,prices,start,end,cost):
    rows = []
    for offset in range(21):
        result = replay(prices,days,start,end,offset,cost,selector=signal)
        base = replay(prices,days,start,end,offset,cost,selector=passive)
        rows.append((result["strategy"]-result["SPY"],result["strategy"]-result["QQQ"],
                     result["drawdown"]-base["drawdown"]))
    return [(round(100*median(v),2),sum(x>1e-10 for x in v),sum(x< -1e-10 for x in v))
            for v in zip(*rows)]


if __name__ == "__main__":
    days,prices = data()
    print(days[-1],signal(prices, days, len(days)-1))
    for start,end in (("2017","2023"),("2023","2027"),("2017","2027")):
        for cost in (10,30):
            print(start,end,cost,compare(days,prices,start,end,cost))
