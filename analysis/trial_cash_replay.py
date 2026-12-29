"""Replay the trial cash accrual calculation on historical DBC and SPY holds."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from statistics import mean
from analysis.dbc_distributions import CACHE, load, normalize_bars
from finance_ai.trial_distributions import calculate

LEGS = {"strategy":"DBC","control":"SPY"}


def hold(days, raw, adjusted, actions):
    if len(days)!=63 or days!=sorted(set(days)):
        raise ValueError("Expected 63 ordered sessions")
    start,end = days[0],days[-1]
    opened = datetime.fromisoformat(start+'T09:30').replace(tzinfo=ZoneInfo('America/New_York'))
    orders = []
    def growth(bars,s):
        return bars[s][end]["c"]/bars[s][start]["o"]
    for leg,s in LEGS.items():
        orders.append(dict(symbol=s,side="buy",leg=leg,execution_session=start,
                           filled_at=opened.isoformat(),filled_qty=100/raw[s][start]["o"]))
    def gap(bars):
        return growth(bars,"DBC")-growth(bars,"SPY")
    snapshot = dict(report=dict(comparison_status="measured",excess_return=gap(raw)),
                    marks=[dict(execution_session=end)],orders=orders,
                    plan=dict(initial_cash_each_leg=100))
    selected = [(k,a) for k,a in actions if a["symbol"] in LEGS.values()]
    result = calculate(snapshot,lambda *_:selected)
    if result["status"]!="provisional":
        raise ValueError(result["status"])
    def cash_growth(s):
        paid = sum(float(a["rate"]) for _,a in selected
                   if a["symbol"]==s and start<a["ex_date"]<=end)
        return (raw[s][end]["c"]+paid)/raw[s][start]["o"]
    expected = cash_growth("DBC")-cash_growth("SPY")
    if abs(result["estimated_excess"]-expected)>1e-10:
        raise ValueError("Ledger disagrees with per-share cash calculation")
    return dict(start=start,end=end,price=100*gap(raw),cash=100*result["estimated_excess"],
                adjusted=100*gap(adjusted))


def replay():
    data = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    sample = load(CACHE)
    names = list(LEGS.values())
    dates,adj = normalize_bars(data["bars"],names,"SPY")
    days,raw = normalize_bars(sample["raw"],names,"SPY")
    if len(days)!=127 or days!=dates[-127:] or days[-1]!="2026-12-28":
        raise ValueError("Unexpected dates")
    return [hold(days[i:i+63],raw,adj,sample["actions"]) for i in range(len(days)-62)]


if __name__=="__main__":
    rows = replay()
    print(len(rows),rows[0],rows[-1])
    for a,b in (("price","cash"),("cash","adjusted")):
        shifts = [r[b]-r[a] for r in rows]
        print(a,b,"reversals",sum(r[a]*r[b]<0 for r in rows),
              "shift min/mean/max",min(shifts),mean(shifts),max(shifts))
    print("wins",{key:sum(r[key]>0 for r in rows) for key in ("price","cash","adjusted")})
