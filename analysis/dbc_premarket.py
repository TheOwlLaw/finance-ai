"""Premarket relative returns and subsequent DBC vs SPY price moves."""
from statistics import mean, median
from analysis.dbc_daytime import ROOT, MIN, stamp, load, parse_timestamp, isfinite

FUNDS = ("DBC","SPY")


def index(data):
    result = {}
    for s in FUNDS:
        rows = data[s]
        result[s] = {parse_timestamp(b["t"]):b for b in rows}
        if None in result[s] or len(result[s])!=len(rows):
            raise ValueError("Bad minute index")
    return result


def relative(bars,start,end,field):
    def ratio(s):
        first,last = (float(bars[s][t][field]) for t in (start,end))
        if not all(isfinite(x) and x>0 for x in (first,last)):
            raise ValueError("Bad print")
        return last/first
    return 100*(ratio("DBC")-ratio("SPY"))


def signal(bars,prior,day):
    close = stamp(prior,"close")-MIN
    opening = stamp(day,"open")
    if not all(close in bars[s] for s in FUNDS):
        return None
    for i in range(21,31):
        t = opening-i*MIN
        if all(t in bars[s] for s in FUNDS):
            return relative(bars,close,t,"c")
    return None


def sample(saved):
    bars = index(saved["data"])
    days = saved["sessions"]
    for prior,day in zip(days,days[1:]):
        x = signal(bars,prior,day)
        a,b = stamp(day,"open")+5*MIN,stamp(day,"close")-10*MIN
        y = relative(bars,a,b,"o") if all(t in bars[s] for s in FUNDS for t in (a,b)) else None
        yield day["date"],x,y


def summary(rows):
    if len(set(d for d,x,y in rows))!=len(rows):
        raise ValueError("Duplicate day")
    valid = [(x,y) for d,x,y in rows if x is not None and y is not None and x!=0]
    print(len(rows),sum(x is not None for _,x,_ in rows),len(valid))
    def contrast(pairs):
        return mean(y for x,y in pairs if x>0)-mean(y for x,y in pairs if x<0)
    if min(sum(x*s>0 for x,y in valid) for s in (-1,1))>=2:
        values = [contrast(valid[:i]+valid[i+1:]) for i in range(len(valid))]
        print("positive minus negative, leave-one-out range",round(contrast(valid),4),
              round(min(values),4),round(max(values),4))
    for sign in (1,-1):
        group = [y for x,y in valid if x*sign>0]
        if group:
            print(sign,len(group),round(mean(group),4),round(median(group),4),sum(y>0 for y in group))


if __name__=="__main__":
    for folder in (ROOT,ROOT.with_name("dbc-overnight-unselected")):
        rows = [r for p in sorted(folder.glob("*.json")) for r in sample(load(p))]
        print(folder)
        summary(rows)
