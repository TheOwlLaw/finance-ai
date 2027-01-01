"""What would a perfect SPY substitution have to overcome? Historical diagnostic only."""
from math import prod
from statistics import median
from analysis.chip_attention_dec29 import ROOT,load
from finance_ai.chip_leadership import panel


def block(days,prices,start,bps):
    if start<20 or start+20>len(days) or not 0<=bps<10000:
        raise ValueError("Incomplete lookback, hold or invalid fee")
    fee = (10000-bps)/(10000+bps)
    base,control,gains = [],[],[]
    held = None
    wealth = 1.
    trades = 0
    for i in range(start,start+20):
        def trailing(s):
            return prices[s][days[i-1]]["c"]/prices[s][days[i-20]]["o"]
        def intraday(s):
            bar = prices[s][days[i]]
            return bar["c"]/bar["o"]*fee
        spy = intraday("SPY")
        target = "SOXX" if trailing("SOXX")>trailing("SPY") else "SPY"
        pick = intraday(target)
        if target!=held:
            if held:
                wealth *= prices[held][days[i]]["o"]*(1-bps/10000)
                trades += 1
            wealth /= prices[target][days[i]]["o"]*(1+bps/10000)
            trades += 1
            held = target
        base.append(pick)
        control.append(spy)
        if spy>pick:
            gains.append(spy/pick)
    hold = prices["SPY"][days[start+19]]["c"]/prices["SPY"][days[start]]["o"]*fee
    wealth *= prices[held][days[start+19]]["c"]*(1-bps/10000)
    trend = prod(base)
    upper = trend
    needed = 0
    for gain in sorted(gains,reverse=True):
        if upper<=hold+1e-12:
            needed += 1
        upper *= gain
    return dict(overnight=wealth,trades=trades+1,hold=hold,trend=trend,control=prod(control),upper=upper,
                needed=needed if upper>hold+1e-12 else None)


def evaluate(days,prices,calendar,bps):
    if days!=[d["date"] for d in calendar] or days!=sorted(set(days)):
        raise ValueError("Invalid calendar")
    rows = []
    i = 20
    while i+20<=len(days):
        if any(d["open"]!="09:30" or d["close"]!="16:00" for d in calendar[i:i+20]):
            i += 1
            continue
        rows.append(block(days,prices,i,bps))
        i += 20
    return rows


if __name__=="__main__":
    days,prices,_ = panel()
    calendar = load(ROOT/"calendar.json")
    for fee in (0,10,30):
        rows = evaluate(days,prices,calendar,fee)
        print(fee,len(rows))
        for key in ("control","trend","upper","overnight"):
            differences = [100*(r[key]-r["hold"]) for r in rows]
            print(key,round(median(differences),3),sum(d>1e-10 for d in differences))
        print("overnight vs trend",sum(r["overnight"]>r["trend"]+1e-12 for r in rows),median(r["trades"] for r in rows))
        print("trend vs intraday",sum(r["trend"]>r["control"]+1e-12 for r in rows))
        print("need",[(k,sum(r["needed"]==k for r in rows)) for k in (0,1,2,None)])
