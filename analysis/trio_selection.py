"""How exceptional is the registered trio among equal-dollar portfolios?"""
from itertools import combinations
from statistics import mean, median

from analysis.trio_comparison import TRIO, calls, early, recent, read


def returns(window, bars, symbols, bps=10):
    if not window or len(set(symbols)) != len(symbols) or not 0 <= bps < 10000:
        raise ValueError("Invalid comparison")
    factor = (10000-bps)/(10000+bps)
    net = {s:100*(bars[s][window[-1]]["c"]/bars[s][window[0]]["o"]*factor-1)
           for s in symbols}
    return {group:mean(net[s] for s in group) for group in combinations(sorted(symbols),3)}, net


def top(scores):
    return min(scores, key=lambda group:(-scores[group],group))


def rank(scores, group):
    return 1+sum(v>scores[group]+1e-10 for v in scores.values())


def walk(samples, fixed):
    previous = None
    for scores, net in samples:
        if previous is not None:
            chosen = top(previous)
            yield dict(chosen=chosen, prior_winner=scores[chosen]-net["SPY"],
                       fixed=scores[fixed]-net["SPY"], universe=mean(scores.values())-net["SPY"])
        previous = scores


def panel(grid, bars, symbols, step=21):
    fixed = tuple(sorted(TRIO))
    runs = [returns(grid[i:i+step*((len(grid)-i)//step)], bars, symbols) for i in range(step)]
    scores = {g:median(s[g] for s,_ in runs) for g in runs[0][0]}
    spy = median(n["SPY"] for _,n in runs)
    winners = [g for g,v in scores.items() if v>spy+1e-10]
    print(grid[0],grid[-1], "groups",len(scores),"fixed rank",rank(scores,fixed),
          "top",top(scores),"beat SPY",len(winners),"without QQQ",sum("QQQ" not in g for g in winners))
    print("median returns", {s:round(median(n[s] for _,n in runs),2) for s in symbols})
    blocks = [returns(grid[i:i+63],bars,symbols) for i in range(0,len(grid)-62,63)]
    rows = list(walk(blocks,fixed))
    print("next block",len(rows))
    for key in ("prior_winner","fixed","universe"):
        gaps = [r[key] for r in rows]
        print(key, "wins",sum(x>1e-10 for x in gaps),"mean",round(mean(gaps),3),
              "median",round(median(gaps),3))
    return scores,spy


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    previous = None
    for days,bars in (early(strategy["symbols"]), recent(strategy)):
        grid = [d for d,_ in calls(days,bars,strategy) if d >= "2007"]
        scores, spy = panel(grid,bars,strategy["symbols"])
        if previous:
            winner = top(previous)
            print("earlier winner",winner,"later rank",rank(scores,winner),
                  "later gap pp",round(scores[winner]-spy,2))
        previous = scores
