"""Does the selector time its holdings better than shifted allocations?"""
from math import isclose,expm1
from analysis.rotation_years import contributions
from statistics import median
from analysis.selector_votes import calls,early,panel,read,votes,plurality,simulate,wealth


def turnover(labels):
    return sum(int(bool(a))+int(bool(b)) for a,b in zip([None]+labels,labels+[None]) if a!=b)


def matched(labels):
    count = turnover(labels)
    for k in range(1,len(labels)):
        shifted = labels[k:]+labels[:k]
        if shifted!=labels and turnover(shifted)==count:
            yield shifted


def resolve(rules,momentum):
    return [m if s=="Momentum" else s for s,m in zip(rules,momentum,strict=True)]


def compare(days,bars,rules,momentum,fee):
    labels = resolve(rules,momentum)
    def value(targets):
        return wealth(days,bars,targets,21,fee)
    actual = value(labels)
    schedule = {d:(s,False) for d,s in zip(days[::21],labels,strict=True)}
    reference = simulate(days,bars,schedule,fee)["base"]["net"]+1
    if not isclose(actual,reference,rel_tol=1e-10):
        raise ValueError("Wealth mismatch")
    shifted = [value(x) for x in matched(labels)]
    choices = [value(resolve(rules[k:]+rules[:k],momentum)) for k in range(1,len(rules))]
    def diagnostic(values):
        if not values:
            return None
        return (len(values),100*(actual/median(values)-1),100*sum(x<actual-1e-10 for x in values)/len(values))
    def delayed(targets):
        return wealth(days[21:],bars,targets,21,fee)
    # Restart both accounts at block two. The lagged rule can only use earlier ballots.
    lag = resolve(rules[:-1],momentum[1:])
    def years(targets):
        return contributions(days[21:],bars,dict(zip(days[21::21],[(s,False) for s in targets],strict=True)),fee)
    fresh,stale = years(labels[1:]),years(lag)
    changes = [fresh[y]-stale[y] for y in fresh]
    improvement = delayed(labels[1:])/delayed(lag)-1
    if not isclose(improvement,expm1(sum(changes)),abs_tol=1e-9):
        raise ValueError("Annual timing differences do not reconcile")
    return diagnostic(shifted),diagnostic(choices),100*improvement,100*expm1(sum(changes)-max(changes))


def replay(days,bars,strategy,fee):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    daily = dict(votes(grid,bars,picks,21,fee))
    for start in range(272,293):
        end = start+(len(grid)-start)//21*21
        span = grid[start:end]
        rules = [plurality([daily[j] for j in range(i-20,i+1)]) for i in range(start,end,21)]
        yield compare(span,bars,rules,[picks[d][0] for d in span[::21]],fee)


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        for fee in (10,30):
            holders,choices,lag,omit = zip(*replay(days,bars,strategy,fee))
            print(days[-1],fee,flush=True)
            for result in (holders,choices):
                values = [r for r in result if r]
                print(len(values),[round(median(x),3) for x in zip(*values)],sum(x[1]>0 for x in values),flush=True)
            print("Lag",round(median(lag),3),sum(x>0 for x in lag),round(median(omit),3),sum(x>0 for x in omit),flush=True)
