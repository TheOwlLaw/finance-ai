"""Daily DBC trading versus passive SPY using delayed SIP print proxies."""
from datetime import timedelta
from math import isfinite, prod
from pathlib import Path
from statistics import mean, median

from analysis.dbc_attribution import periods, recent, read
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp

ROOT = Path("research_runs/dbc-daytime-v1")
MIN = timedelta(minutes=1)


def marks(rows, sessions):
    prices = {}
    for row in rows:
        t = parse_timestamp(row["t"])
        if not t or t in prices:
            raise ValueError("Invalid or duplicate timestamp")
        prices[t] = float(row["o"])
    def first(t):
        for i in range(5):
            if t+i*MIN in prices:
                p = prices[t+i*MIN]
                if not isfinite(p) or p<=0:
                    raise ValueError("Invalid price")
                return p,i
        raise ValueError(f"No prints near {t}")
    return [(first(stamp(d,"open")+5*MIN),first(stamp(d,"close")-10*MIN)) for d in sessions]


def compare(dbc, spy, bps):
    if not dbc or len(dbc)!=len(spy) or not 0<=bps<10000:
        raise ValueError("Invalid pairs or cost")
    factor = (1-bps/10000)/(1+bps/10000)
    daily = prod(b[0]/a[0]*factor for a,b in dbc)
    def hold(series):
        return series[-1][1][0]/series[0][0][0]*factor
    return dict(daily=100*(daily-1),spy=100*(hold(spy)-1),
                gap=100*(daily-hold(spy)),vs_dbc=100*(daily-hold(dbc)))


def sample():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days,bars = recent(strategy)
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    ROOT.mkdir(parents=True,exist_ok=True)
    for row in periods(days,bars,strategy):
        a,b = row["entry"],row["end"]
        path = ROOT/f"{a}-{b}.json"
        if not path.exists():
            sessions = broker.calendar(a,b)
            data = market.adjusted_minutes_batch(["DBC","SPY"],a,b+"T23:59:59Z")
            store(path,dict(sessions=sessions,data=data))
        saved = load(path)
        sessions = saved["sessions"]
        expected = days[days.index(a):days.index(b)+1]
        if len(expected)!=21 or [d["date"] for d in sessions]!=expected:
            raise ValueError("Calendar mismatch")
        yield a,marks(saved["data"]["DBC"],sessions),marks(saved["data"]["SPY"],sessions)


if __name__=="__main__":
    rows = []
    for a,d,s in sample():
        rows.append((d,s))
        print(a,"delayed DBC marks",sum(i>0 for pair in d for _,i in pair),flush=True)
    for cost in (0,2,5,read("config/paper_trial_v1.json")["cost_bps_each_fill"]):
        results = [compare(d,s,cost) for d,s in rows]
        print(cost,{k:round(mean(r[k] for r in results),3) for k in results[0]},
              "median gap",round(median(r["gap"] for r in results),3),"wins",sum(r["gap"]>0 for r in results))
