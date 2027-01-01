"""Test a single day-two rotation after relative weakness on day one."""
from statistics import mean, median
from analysis.dbc_attribution import early, periods, read, recent
from analysis.dbc_daytime import sample


def evaluate(dbc, spy, bps):
    if len(dbc)!=21 or len(spy)!=21 or not 0<=bps<10000:
        raise ValueError("Expected 21 sessions and valid trading costs")
    cost = (1-bps/10000)/(1+bps/10000)
    def growth(series, start=0):
        return series[-1][1][0]/series[start][0][0]*cost
    def day_one(series):
        return series[0][1][0]/series[0][0][0]
    switch = day_one(dbc)<day_one(spy)
    held = growth(dbc)
    strategy = dbc[1][0][0]/dbc[0][0][0]*cost*growth(spy,1) if switch else held
    return dict(switch=switch, remaining=100*(growth(dbc,1)-growth(spy,1)),
                gain=100*(strategy-held), gap=100*(strategy-growth(spy)))


def daily(days,bars,strategy):
    for row in periods(days,bars,strategy):
        window = days[days.index(row["entry"]):days.index(row["end"])+1]
        def prices(s):
            return [((bars[s][d]["o"],0),(bars[s][d]["c"],0)) for d in window]
        yield row["entry"],prices("DBC"),prices("SPY")


def summary(data,fee):
    rows = [evaluate(d,s,fee) for _,d,s in data]
    for switch in (True,False):
        values = [r["remaining"] for r in rows if r["switch"]==switch]
        if values:
            print("switch",switch,len(values),"remaining DBC gap",round(mean(values),3),
                  "wins",sum(v>0 for v in values))
    for key in ("gain","gap"):
        values = sorted(r[key] for r in rows)
        print(key,round(mean(values),3),"median",round(median(values),3),
              "wins",sum(v>0 for v in values),"without best",round(mean(values[:-1]),3))


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        print(days[0],"daily")
        summary(daily(days,bars,strategy),plan["cost_bps_each_fill"])
    print("Recent minute marks")
    minute = list(sample())
    fee = plan["cost_bps_each_fill"]
    summary(minute,fee)
    def decisions(data):
        return {date:evaluate(d,s,fee)["switch"] for date,d,s in data}
    reference = decisions(daily(*recent(strategy),strategy))
    delayed = decisions(minute)
    if reference.keys()!=delayed.keys():
        raise ValueError("Mismatched start dates")
    print("Changed decisions",[d for d in delayed if reference[d]!=delayed[d]])
