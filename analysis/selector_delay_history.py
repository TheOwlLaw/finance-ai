"""Replay the registered timing test using 10 bps for voting at both costs."""
from statistics import median
from analysis.selector_forward import forecast
from analysis.selector_delay import targets,compare,verdict
from analysis.selector_votes import BLOCKS,calls,early,panel,read,votes,plurality


def observations(days,bars,strategy):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    indices = {d:i for i,d in enumerate(days)}
    daily = dict(votes(grid,bars,picks,21,10))
    decisions = {}
    for i in range(BLOCKS*21+20,len(grid)-20):
        rule = plurality([daily[j] for j in range(i-20,i+1)])
        momentum = picks[grid[i]][0]
        decisions[i] = dict(rule=rule,momentum=momentum,start=grid[i],end=grid[i+20],
                            target=momentum if rule=="Momentum" else rule)
        if i%63==0:
            end = indices[grid[i]]
            live = forecast(days[end-399:end],bars,strategy)
            if any(live[k]!=decisions[i][k] for k in ("rule","momentum","target")):
                raise ValueError("Live and historical decisions diverge")
        if i-42 not in decisions:
            continue
        trio = [decisions[j] for j in (i-42,i-21,i)]
        choices = targets(trio)
        scores = compare(grid[i-21:i+21],bars,choices,[10,30])
        yield dict(start=grid[i-21],end=grid[i+20],prior=trio[0]["rule"],
                   status=verdict(choices,scores),
                   all_spy=all(r["current"]=="SPY" for r in choices),
                   lag=scores[0]["current"]-scores[0]["delayed"],
                   spy=scores[0]["current"]-scores[0]["SPY"],
                   qqq=scores[0]["current"]-scores[0]["QQQ"])


def summarize(rows):
    distinct = [r for r in rows if not r["status"].startswith("Inconclusive")]
    return dict(total=len(rows),different=len(distinct),
                spy_tie=sum(r["all_spy"] for r in distinct),
                passed=sum(r["status"]=="Passed" for r in distinct),
                **{key:round(median(r[key] for r in distinct),3) if distinct else None
                   for key in ("lag","spy","qqq")})


def history(strategy):
    for source in (early,panel):
        rows = list(observations(*source(strategy["symbols"]),strategy))
        yield dict(first=rows[0]["start"],last=rows[-1]["end"],all=summarize(rows),
                   qqq=summarize([r for r in rows if r["prior"]=="QQQ"]),
                   nonoverlap=summarize(rows[::42]))


def table(root):
    from analysis.selector_forward import digest
    records = read(root/"analysis/selector_delay_history.json")
    if digest(records)!="0db1a0e9eca8e99f400b3e086d78b949fe1013e7ccb320e0def58350000d6e75":
        raise ValueError("Changed historical summary")
    return [{"Archive":r["first"][:4]+" to "+r["last"][:4],"QQQ starts":r["qqq"]["total"],
             "Same holdings":r["qqq"]["total"]-r["qqq"]["different"],
             "Different holdings":r["qqq"]["different"],"Passed":r["qqq"]["passed"],
             "Median vs SPY (pp)":r["qqq"]["spy"]} for r in records]


if __name__=="__main__":
    from json import dumps
    strategy = read("config/paper_trial_v1.json")["strategy"]
    print(dumps(list(history(strategy)),indent=2))
