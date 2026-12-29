"""Chronological price-only comparator for the December 29 news hypothesis."""
from statistics import mean,median
from analysis.chip_attention_dec29 import CALL, PIN, ROOT, digest, gaps, load, publish
from finance_ai.chip_leadership import panel, clients


def features(history):
    if len(history)!=20:
        raise ValueError("Expected 20 preceding sessions")
    base = median(history)
    return base,median(history[-5:])>base


def predict(prior,state):
    # One pseudo-hit and one pseudo-miss. Fit only on completed regular days.
    hits = [hit for regime,hit in prior if regime==state]
    return (sum(hits)+1)/(len(hits)+2)


def replay(values,calendar):
    if len(values)!=len(calendar) or [d["date"] for d in calendar]!=sorted({d["date"] for d in calendar}):
        raise ValueError("Mismatched dates")
    prior,rows = [],[]
    for i,day in enumerate(calendar):
        if day["open"]!="09:30" or day["close"] not in ("13:00","16:00"):
            raise ValueError("Unexpected session")
        if i<20 or day["close"]!="16:00":
            continue
        base,state = features(values[i-20:i])
        p = predict(prior,state)
        hit = values[i]>base
        if len(prior)>=252:
            rows.append((day["date"],hit,p,(sum(h for _,h in prior)+1)/(len(prior)+2)))
        prior.append((state,hit))
    return rows,prior


def run():
    call = load(CALL)
    raw = load(ROOT/"baseline.json")
    if digest(call)!=PIN or digest(raw)!=call["baseline"]:
        raise ValueError("Changed forecast evidence")
    base,state = features(gaps(raw,call["days"]))
    days,prices,sha = panel()
    if days[-1]>=call["day"]["date"] or base!=call["median_pp"]:
        raise ValueError("Unexpected cutoff")
    path = ROOT/"calendar.json"
    if not path.exists():
        publish(path,clients()[0].calendar(days[0],days[-1]))
    calendar = load(path)
    if days!=[d["date"] for d in calendar]:
        raise ValueError("Missing days")
    values = []
    for d in days:
        def growth(s):
            return prices[s][d]["c"]/prices[s][d]["o"]
        values.append(100*abs(growth("SOXX")-growth("SPY")))
    rows,prior = replay(values,calendar)
    print(sha,digest(calendar))
    print(len(prior),sum(h for _,h in prior),state,predict(prior,state),sum(r==state for r,_ in prior))
    for start,end in (("2017","2020"),("2020","2023"),("2023","2027"),("2017","2027")):
        group = [r for r in rows if start<=r[0]<end]
        print(group[0][0],group[-1][0],len(group),sum(r[1] for r in group),
              [round(mean((r[j]-r[1])**2 for r in group),6) for j in (2,3)])


if __name__=="__main__":
    run()
