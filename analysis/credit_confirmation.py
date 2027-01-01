"""Cross-horizon credit confirmation for a stock and Treasury rotation."""
from statistics import median
from analysis.weekly_credit import older,recent,read
from analysis.expiry_veto import simulate


def choose(days,bars,i):
    if not 126<=i<len(days):
        raise ValueError("Need 127 completed sessions")
    def growth(s,n):
        return bars[s][days[i]]["c"]/bars[s][days[i-n]]["c"]
    votes = sum(growth("HYG",n)<growth("IEI",n) for n in (5,21,63))
    weak = growth("SPY",126)<=1
    return ("IEF" if weak and votes>=2 else "SPY",
            "IEF" if weak else "SPY",
            "IEF" if votes>=2 else "SPY")


def evaluate(days,bars,start,cost):
    signals = {days[i+1]:choose(days,bars,i) for i in range(126,len(days)-1) if days[i+1]>=start}
    dates = list(signals)
    rows = []
    for k in range(21):
        window = dates[k:k+21*((len(dates)-k)//21)]
        def run(j):
            schedule = {d:(signals[d][j],False) for d in window[::21]}
            return simulate(window,bars,schedule,cost)
        both,trend,credit = map(run,range(3))
        a,b,c,s = both["base"],trend["base"],credit["base"],both["spy"]
        rows.append([100*(a["net"]-s["net"]),100*(a["net"]-b["net"]),
                     100*(c["net"]-s["net"]),100*(a["drawdown"]-s["drawdown"]),a["trades"],
                     100*((1+a["net"])/(1+s["net"])-1)])
    print(start,dates[-1],cost)
    for key,col in zip(("both vs spy","both vs trend","credit vs spy","drawdown gain","trades","relative wealth"),zip(*rows)):
        print(key,*(round(x,3) for x in (min(col),median(col),max(col))),sum(x>1e-8 for x in col))


if __name__=="__main__":
    names = read("config/paper_trial_v1.json")["strategy"]["symbols"]
    for source,start in ((older,"2008"),(recent,"2017")):
        days,bars = source(names)
        for cost in (10,30):
            evaluate(days,bars,start,cost)
        for left,right in ([("2008","2010"),("2010","2017")] if start=="2008" else
                           [("2017","2020"),("2020","2021"),("2021","2023"),("2023","2027")]):
            evaluate([d for d in days if d<right],bars,left,10)
