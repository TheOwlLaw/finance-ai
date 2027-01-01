"""Check the economic value of QQQ probability changes using matured outcomes."""
from statistics import mean, median, correlation
from analysis.relative_calibration import STEP, forecasts, initialize


def gap(days, bars, i):
    if i < 0 or i+STEP > len(days):
        raise ValueError("Incomplete block")
    def growth(s):
        return bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"]
    return 100*(growth("QQQ")-growth("SPY"))*9990/10010


class Payoffs:
    def __init__(self):
        self.totals = [0.,0.]
        self.counts = [0,0]

    def add(self, value):
        k = int(value>0)
        self.totals[k] += value
        self.counts[k] += 1

    def predict(self, probability):
        loss, win = [v/n for v,n in zip(self.totals,self.counts)]
        return (1-probability)*loss + probability*win


def walk(prior, outcomes, probabilities):
    pay = Payoffs()
    for x in prior:
        pay.add(x)
    for i, probs in enumerate(probabilities):
        if i >= STEP:
            pay.add(outcomes[i-STEP])
        estimates = tuple(pay.predict(p) for p in probs)
        yield estimates, sum(pay.totals)/sum(pay.counts), outcomes[i]


def main():
    models, (days,bars), test = initialize()
    history = [gap(days,bars,i) for i in range(127,len(days)-STEP+1) if days[i]>="2007"]
    probs = [p for p,_ in forecasts(models,*test)]
    outcomes = [gap(*test,127+i) for i in range(len(probs))]
    rows = list(walk(history,outcomes,probs))
    for k in (0,1):
        stats = []
        for offset in range(STEP):
            sample = rows[offset::STEP]
            predictions, baseline, actual = zip(*sample)
            predicted = [v[k] for v in predictions]
            def error(x):
                return mean((p-y)**2 for p,y in zip(x,actual))**.5
            stats.append((error(predicted),error(baseline),correlation(predicted,actual),
                          sum(p<=0 for p in predicted),mean(actual),
                          mean(y if p>b else 0 for p,b,y in zip(predicted,baseline,actual)),
                          mean(y*(int(p>b)-1) for p,b,y in zip(predicted,baseline,actual))))
        print(k, "model and baseline RMSE, correlation, nonpositive calls, actual gap, selective gap, difference vs always QQQ")
        for c in zip(*stats):
            print(*(round(v,5) for v in (min(c),median(c),max(c))))
        print("lower error",sum(r[0]<r[1] for r in stats))
    for group in (True,False):
        values = [v for v in outcomes if (v>0)==group]
        print("wins" if group else "losses/ties",len(values),mean(values))


if __name__ == "__main__":
    main()
