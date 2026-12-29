"""Does the cross-fund winning margin predict a subsequent win over SPY?"""
from math import exp
from statistics import mean,median
from analysis.leader_feed import panel, ranks, read
from analysis.early_cycles import history


def observations(days,prices,plan):
    for i in range(126,len(days)-21):
        symbol,lead,_ = ranks(days[i-126:i+1],prices,plan)
        if symbol in (None,"SPY"):
            continue
        def move(s):
            return prices[s][days[i+21]]["c"]/prices[s][days[i+1]]["o"]
        gap = 100*(move(symbol)-move("SPY"))*9990/10010
        yield (i-126)%21,days[i+1],symbol,lead,gap


def probability(intercept,slope,lead):
    score = max(-40,min(40,intercept+slope*lead/10))
    return 1/(1+exp(-score))


def fit(rows):
    # Newton updates for logistic regression with unit ridge on both coefficients.
    a = b = 0.
    for _ in range(20):
        u,v,aa,ab,bb = -a,-b,1.,0.,1.
        for _,_,_,lead,gap in rows:
            x = lead/10
            p = probability(a,b,lead)
            w = p*(1-p)
            u += (gap>0)-p
            v += x*((gap>0)-p)
            aa += w
            ab += w*x
            bb += w*x*x
        det = aa*bb-ab*ab
        da,db = (bb*u-ab*v)/det,(aa*v-ab*u)/det
        a,b = a+da,b+db
        if abs(da)+abs(db)<1e-10:
            break
    return a,b


def evaluate(train,test,lead):
    if max(r[1] for r in train)>=min(r[1] for r in test):
        raise ValueError("Training entries must precede evaluation")
    rows = []
    for k in range(21):
        past = [r for r in train if r[0]==k]
        future = [r for r in test if r[0]==k]
        if not future or not past:
            raise ValueError("Missing schedule")
        a,b = fit(past)
        base,_ = fit([(*r[:3],0,r[4]) for r in past])
        constant = probability(base,0,0)
        model = mean((probability(a,b,r[3])-(r[4]>0))**2 for r in future)
        null = mean((constant-(r[4]>0))**2 for r in future)
        rows.append((b,constant,probability(a,b,lead),model,null,len(future)))
    return [round(median(col),5) for col in zip(*rows)],sum(r[3]<r[4] for r in rows),sum(r[3]<.25 for r in rows)


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    train = list(observations(*history(plan["symbols"]),plan))
    days,prices = panel(plan["symbols"])
    test = list(observations(days,prices,plan))
    symbol,lead,_ = ranks(days[-127:],prices,plan)
    print(days[-1],symbol,lead)
    for label,group in (("all",test),("through 2022",[r for r in test if r[1]<"2023"]),
                        ("recent",[r for r in test if r[1]>="2023"]),
                        ("DBC",[r for r in test if r[2]=="DBC"])):
        print(label,evaluate(train,group,lead))
