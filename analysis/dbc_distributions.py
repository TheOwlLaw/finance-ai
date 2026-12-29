"""Audit the archived December 28 ranking against unadjusted closes and cash."""
from pathlib import Path
from math import isfinite
from analysis.dbc_volume import balance, sip
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import normalize_bars

CACHE = Path("research_runs/dec28-distribution-check.json")


def audit(days, adjusted, raw, actions, n):
    if len(days)<=n or days!=sorted(set(days)) or n<1:
        raise ValueError("Invalid horizon")
    start,end = days[-1-n],days[-1]
    paid = dict.fromkeys(adjusted,0.)
    seen = set()
    for kind,a in actions:
        if kind!="cash_dividends" or a["id"] in seen:
            raise ValueError("Check corporate action")
        seen.add(a["id"])
        if not start<a["ex_date"]<=end:
            continue
        rate = float(a["rate"])
        if not isfinite(rate) or rate<=0 or a["ex_date"] not in days or a["special"] is not False:
            raise ValueError("Review dividend")
        paid[a["symbol"]] += rate
    def returns(s):
        price = raw[s][end]["c"]/raw[s][start]["c"]-1
        cash = price+paid[s]/raw[s][start]["c"]
        adj = adjusted[s][end]["c"]/adjusted[s][start]["c"]-1
        return tuple(round(v*100,4) for v in (price,cash,adj))
    return {s:returns(s) for s in adjusted}


if __name__ == "__main__":
    data = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    names = data["strategy"]["symbols"]
    dates, adjusted = normalize_bars(data["bars"],names,"SPY")
    days = dates[-127:]
    if len(days)!=127 or days[-1]!="2026-12-28":
        raise ValueError("Wrong cutoff")
    if not CACHE.exists():
        market = clients()[1]
        if market.feed!="sip":
            raise ValueError("Wrong feed")
        raw = {s:market._bars(s,days[0],days[-1]+"T23:59:59Z","1Day","raw") for s in names}
        actions = list(market.corporate_actions(names,days[0],"2027-03-28"))
        store(CACHE,dict(raw=raw,actions=actions))
    sample = load(CACHE)
    ds,bars = normalize_bars(sample["raw"],names,"SPY")
    if ds!=days or any(sorted(bars[s])!=days for s in names):
        raise ValueError("Date mismatch")
    for horizon in (21,126):
        print(horizon,audit(days,adjusted,bars,sample["actions"],horizon))
    print("Raw votes",balance(days[-22:],bars["DBC"],sip(sample["raw"],days)))
    print("Adjusted votes",balance(days[-22:],adjusted["DBC"],sip(data["bars"],dates)))
