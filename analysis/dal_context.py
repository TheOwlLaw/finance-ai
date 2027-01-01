"""Measure pre-disclosure DAL movement separately from the five-session forecast."""
from pathlib import Path
from statistics import mean, median
from analysis.dal_history import document, reconcile, DOCS
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import normalize_bars, NY
from finance_ai.timeutils import parse_timestamp, utc_now

PEERS = ("UAL", "AAL", "LUV", "ALK")
NAMES = ("DAL", "SPY", "JETS", *PEERS)
OUT = Path("research_runs/dal-context-20261218.json")


def history():
    if not OUT.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        cal = broker.calendar("2016-01-04", "2026-12-18")
        raw = market.daily_bars_batch(NAMES,"2016-01-04","2026-12-18T23:59:59Z")
        trades = market._bars("DAL","2026-12-16","2026-12-18T23:59:59Z","1Day","raw")
        store(OUT,dict(days=[d["date"] for d in cal],raw=raw,trades=trades,observed=utc_now().isoformat()))
    data = load(OUT)
    days, bars = normalize_bars(data["raw"],NAMES,"SPY")
    if days != data["days"] or days[-1]!="2026-12-18" or any(sorted(bars[s])!=days for s in NAMES):
        raise ValueError("Unexpected panel")
    return days, bars, data["trades"]


def returns(bars, start, end, field="c"):
    r = {s:bars[s][end]["c"]/bars[s][start][field]-1 for s in NAMES}
    return dict(DAL=r["DAL"], SPY=r["SPY"], JETS=r["JETS"], peers=mean(r[s] for s in PEERS))


def divergence(r):
    return max(r["peers"],r["JETS"]) < r["DAL"] < r["SPY"]


def cohorts(days,bars,matched=True):
    """Use the next open after each signal and avoid overlapping holdings."""
    eligible = 3
    for i in range(3,len(days)-5):
        if i < eligible:
            continue
        if matched and not divergence(returns(bars,days[i-3],days[i])):
            continue
        yield days[i],returns(bars,days[i+1],days[i+5],"o")
        eligible = i+5


def stats(rows, fee):
    def net(r,bp):
        return (1+r)*(10000-bp)/(10000+bp)-1
    gaps = [{k:100*(net(r["DAL"],fee)-net(r[k],10)) for k in ("SPY","JETS","peers")}
            for _,r in rows]
    if not gaps:
        return None
    return dict(count=len(rows),both=sum(min(g["SPY"],g["JETS"])>0 for g in gaps),
                all_three=sum(min(g.values())>0 for g in gaps),
                median_pp={k:round(median(g[k] for g in gaps),3) for k in gaps[0]})


def main():
    days,bars,trades = history()
    _,initial,form = map(document,DOCS)
    opening = int(initial.findtext(".//sharesOwnedFollowingTransaction/value"))
    _,_,daily = reconcile(opening,form.findall(".//nonDerivativeTransaction"))
    if sorted(daily)!=days[-3:] or [parse_timestamp(t["t"]).astimezone(NY).date().isoformat() for t in trades]!=days[-3:]:
        raise ValueError("Purchase dates differ")
    for day,t in zip(days[-3:],trades):
        print(day,daily[day],t["v"],round(100*daily[day]/t["v"],2))
    for n in (3, 21, 63):
        r=returns(bars,days[-1-n],days[-1])
        print(n,{k:round(100*v,3) for k,v in r.items()})
    # Exclude all three purchase dates from any historical outcome.
    for matched in (False,True):
        rows=list(cohorts(days[:-3],bars,matched))
        print("matched",matched,stats(rows,10),stats(rows,50))
        for start,stop in [("2016","2023"),("2023","2027")]:
            print(start,stats([r for r in rows if start<=r[0]<stop],10))


if __name__=="__main__":
    main()
