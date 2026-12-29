"""Does lead size improve expected excess return forecasts after the training cutoff?"""
from statistics import mean, median
from analysis.lead_probability import observations, history, panel, read, ranks
from analysis.leader_lag import compare


def fit(rows):
    x = [r[3]/10 for r in rows]
    y = [r[4] for r in rows]
    center,base = mean(x),mean(y)
    slope = sum((a-center)*(b-base) for a,b in zip(x,y))/(1+sum((a-center)**2 for a in x))
    return base,center,slope


def forecast(models,lead):
    return median(base+(lead/10-center)*slope for base,center,slope in models)


def evaluate(models,rows):
    baseline = median(m[0] for m in models)
    stats = []
    for k in range(21):
        group = [(forecast(models,r[3]),r[4]) for r in rows if r[0]==k]
        errors = [mean((p-y)**2 for p,y in group),mean((baseline-y)**2 for _,y in group),
                  mean(y*y for _,y in group)]
        stats.append(errors)
    return [round(median(v)**.5,4) for v in zip(*stats)],sum(a<b for a,b,_ in stats),sum(a<c for a,_,c in stats)


def schedule(models,days,prices,plan):
    for i in range(126,len(days)-1):
        pick,lead,_ = ranks(days[i-126:i+1],prices,plan)
        yield days[i+1],(pick,pick not in (None,"SPY") and forecast(models,lead)<=0)


def run():
    plan = read("config/paper_trial_v1.json")["strategy"]
    past,old = history(plan["symbols"])
    days,prices = panel(plan["symbols"])
    if past[-1]>=days[0]:
        raise ValueError("Training and evaluation overlap")
    training = list(observations(past,old,plan))
    models = [fit([r for r in training if r[0]==k]) for k in range(21)]
    pick,lead,_ = ranks(days[-127:],prices,plan)
    print("mean, slope, latest",median(m[0] for m in models),median(m[2] for m in models),
          pick,forecast(models,lead))
    rows = list(observations(days,prices,plan))
    picks = dict(schedule(models,days,prices,plan))
    print("DBC",evaluate(models,[r for r in rows if r[2]=="DBC"]))
    for start,end in (("2017","2023"),("2023","2027"),("2017","2027")):
        print(start,end,evaluate(models,[r for r in rows if start<=r[1]<end]))
        grid = [d for d in picks if start<=d<end]
        for fee in (10,30):
            print(fee,compare(grid,prices,picks,21,fee,False))


if __name__=="__main__":
    run()
