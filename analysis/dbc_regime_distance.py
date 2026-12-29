"""Walk-forward nearest historical DBC leaders. No trading connection."""
from statistics import mean, median
import numpy as np

from analysis.dbc_ridge import early, panel, read
from finance_ai.strategy_experiment import choose_target

STEP = 21
WINDOW = 126


def neighbors(x, i, count=5):
    """Require past outcomes to end before today's entire feature window."""
    if i < 0 or i not in x or count < 1:
        raise ValueError("Invalid query")
    distances = sorted((float(np.linalg.norm(x[i]-x[j])),j)
                       for j in x if j+STEP+WINDOW < i)
    selected = []
    for distance,j in distances:
        if all(abs(j-k)>=STEP for k in selected):
            selected.append(j)
        if len(selected)==count:
            break
    return selected


def sample(days,bars,plan):
    names = plan["symbols"]
    levels = np.array([[bars[s][d]["c"] for s in names] for d in days])
    if sorted(set(days))!=days or not np.all(np.isfinite(levels) & (levels>0)):
        raise ValueError("Invalid history")
    returns = np.diff(np.log(levels),axis=0)
    x = {}
    for i in range(WINDOW+1,len(days)+1):
        past = levels[i-WINDOW-1:i]
        if choose_target(dict(zip(names,past.T)),plan)!="DBC":
            continue
        features = []
        for n in (63,126):
            moves = returns[i-1-n:i-1]
            scale = np.maximum(moves.std(axis=0)*np.sqrt(n),1e-8)
            features.extend(np.tanh(moves.sum(axis=0)/scale))
        x[i] = np.array(features)
    return x


def gap(days,bars,i):
    def growth(s):
        return bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"]
    return 100*(growth("DBC")-growth("SPY"))*.999/1.001


def run():
    plan = read("config/paper_trial_v1.json")["strategy"]
    past = {}
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        x = sample(days,bars,plan)
        if source is panel:
            # Keep each vendor's price history and outcome windows separate.
            offset = len(past_days)
            joined = {**past,**{offset+i:v for i,v in x.items()}}
            outcomes = {**old,**{offset+i:(days[i],gap(days,bars,i)) for i in x if i+STEP<=len(days)}}
            available = 0
            rows = []
            for i in x:
                if i<available or i+STEP>len(days):
                    continue
                matches = neighbors(joined,offset+i)
                if len(matches)!=5:
                    continue
                estimate = median(outcomes[j][1] for j in matches)
                rows.append((days[i],estimate,outcomes[offset+i][1]))
                available = i+STEP
            for period in (rows,[r for r in rows if r[0]>="2023"]):
                if period:
                    print("n,correct,DBC wins,MAE,zero MAE,override gain pp",len(period),
                          sum(p*g>0 for _,p,g in period),sum(g>0 for _,_,g in period),
                          mean(abs(p-g) for _,p,g in period),mean(abs(g) for _,_,g in period),
                          mean(-g if p<0 else 0 for _,p,g in period))
            current = offset+len(days)
            for exclude in (None,"2022"):
                pool = {j:v for j,v in joined.items() if j not in outcomes or not exclude
                        or not outcomes[j][0].startswith(exclude)}
                print("current excluding",exclude,[outcomes[j] for j in neighbors(pool,current)])
        else:
            past_days = days
            old = {i:(days[i],gap(days,bars,i)) for i in x if i+STEP<=len(days)}
            past = {i:x[i] for i in old}


if __name__=="__main__":
    run()
