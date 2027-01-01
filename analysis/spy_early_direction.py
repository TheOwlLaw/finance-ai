"""Does weakness in SPY before 06:10 Eastern favor DBC at the next rotation?"""
from statistics import mean
from math import isfinite
from analysis.dbc_premarket import ROOT, MIN, load, stamp, index, FUNDS
from analysis.spy_early_risk import feature


def flag(spy,prior,day,large=False):
    size = feature(spy,prior,day)
    if size is None or (large and not size):
        return None
    t = next(t for i in range(201,211) if (t:=stamp(day,"open")-i*MIN) in spy)
    delta = spy[t]["c"]-spy[stamp(prior,"close")-MIN]["c"]
    return None if delta==0 else delta<0


def prepare(saved,large=False):
    days = saved["sessions"]
    if len(days)!=21 or [d["date"] for d in days]!=sorted(set(d["date"] for d in days)):
        raise ValueError("Expected 21 sessions")
    bars = index(saved["data"])
    def prices(t):
        for i in range(5):
            at = t+i*MIN
            if all(at in bars[s] for s in FUNDS):
                pair = {s:float(bars[s][at]["o"]) for s in FUNDS}
                if not all(isfinite(v) and v>0 for v in pair.values()):
                    raise ValueError("Invalid mark")
                return pair
        raise ValueError("Missing common mark")
    rows = [(flag(bars["SPY"],a,b,large),prices(stamp(b,"open")+5*MIN))
            for a,b in zip(days,days[1:])]
    return rows,prices(stamp(days[-1],"close")-10*MIN)


def replay(rows,end,fee):
    if not rows or not 0<=fee<10000:
        raise ValueError("Invalid replay")
    factor = (10000-fee)/(10000+fee)
    def book(policy):
        held = None
        wealth = 1.
        buys = 0
        for down,prices in rows:
            if policy in FUNDS:
                pick = policy
            elif down is None:
                pick = held or "SPY"
            else:
                pick = "DBC" if down==(policy=="weak") else "SPY"
            if held!=pick:
                if held:
                    wealth *= prices[held]
                wealth *= factor/prices[pick]
                held = pick
                buys += 1
        return wealth*end[held],buys
    spy,_ = book("SPY")
    return {k:(100*(v-spy),n) for k in ("weak","strong","DBC") for v,n in [book(k)]}


def run(large):
    groups = [("leader",sorted(ROOT.glob("*.json"))),
              ("quarter",sorted(ROOT.with_name("dbc-overnight-unselected").glob("*.json"))),
              ("recent",[ROOT.with_name("spy-volatility-dec28.json")])]
    for label,paths in groups:
        blocks = [prepare(load(p),large) for p in paths]
        print(label,len(blocks),sum(x is None for rows,_ in blocks for x,_ in rows))
        for fee in (0,10):
            results = [replay(rows,end,fee) for rows,end in blocks]
            print(fee,{k:(round(mean(r[k][0] for r in results),3),
                          sum(r[k][0]>1e-9 for r in results),round(mean(r[k][1] for r in results),1))
                       for k in results[0]})


if __name__=="__main__":
    run(False)
    run(True)
