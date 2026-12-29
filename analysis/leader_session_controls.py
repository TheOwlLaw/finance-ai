"""Shuffle SPY substitutions within each leader, holding fund counts and costs fixed."""
from itertools import combinations
from statistics import median
from analysis.leader_sessions import early, panel, read, signals, decisions
from analysis.rotation_timing import annual, fills


def controls(rows):
    actual = tuple("SPY" if veto else symbol for symbol,veto in rows)
    groups = {}
    for i,(symbol,_) in enumerate(rows):
        groups.setdefault(symbol,[]).append(i)
    costs = fills(actual)
    for idx in groups.values():
        for i,j in combinations(idx,2):
            if actual[i]==actual[j]:
                continue
            other = list(actual)
            other[i],other[j] = other[j],other[i]
            if fills(other)==costs:
                yield tuple(other)


def evaluate(grid,bars,picks):
    results = []
    for offset in range(21):
        sample = grid[offset:offset+21*((len(grid)-offset)//21)]
        rows = [picks[d] for d in sample[::21]]
        def value(book):
            return annual(book,sample,bars,21,10)
        actual = value(["SPY" if veto else s for s,veto in rows])
        peers = [value(c) for c in controls(rows)]
        if peers:
            results.append((actual-median(peers),actual-value(["SPY"]*len(rows)),
                            sum(v<actual-1e-10 for v in peers)/len(peers),len(peers)))
    if not results:
        return None
    return len(results),sum(x[0]>1e-10 for x in results),[round(median(c),3) for c in zip(*results)]


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        picks = decisions(dict(signals(days,bars,plan)))
        for start,end in (("2006","2017"),("2017","2023"),("2023","2027"),("2017","2027")):
            grid = [d for d in picks if d and start<=d<end]
            if grid:
                print(grid[0],grid[-1],evaluate(grid,bars,picks),flush=True)
