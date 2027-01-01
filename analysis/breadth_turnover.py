"""Secondary cost model. Keep an unchanged holding across rebalance dates."""
from math import prod
from statistics import median


def held(rows, fee):
    result = {}
    for key in ("rotation","filtered","benchmark"):
        last = None
        buys = 0
        factors = []
        for decision, growth in rows:
            symbol = decision[key]
            if symbol=="CASH":
                symbol = None
            if symbol:
                buys += symbol!=last
                factors.append(growth[symbol])
            last = symbol
        # Every purchase is matched by a later sale, including terminal liquidation.
        result[key] = (100*(prod(factors)*((10000-fee)/(10000+fee))**buys-1),2*buys)
    return result


def blocks(history,step=1):
    for i in range(0,len(history)-42,step):
        block = history[i:i+43:21]
        if any(a[1]!=b[0] for a,b in zip(block,block[1:])):
            raise ValueError("Broken schedule")
        yield [(p,g) for _,_,p,g in block]


def compare(history,step=1):
    active = wins = lift = total = 0
    for block in blocks(history,step):
        total += 1
        if all(p["rotation"]==p["filtered"] for p,g in block):
            continue
        active += 1
        scores = [held(block,f) for f in (10,30)]
        lift += all(s["filtered"][0]>s["rotation"][0] for s in scores)
        wins += all(s["filtered"][0]>max(s["rotation"][0],s["benchmark"][0]) for s in scores)
    return total,active,lift,wins


def schedules(history,fee):
    gaps = []
    for offset in range(21):
        path = history[offset::21]
        if not path or any(a[1]!=b[0] for a,b in zip(path,path[1:])):
            raise ValueError("Incomplete schedule")
        result = held([(p,g) for _,_,p,g in path],fee)
        f,r,s = [result[k][0] for k in ("filtered","rotation","benchmark")]
        gaps.append((f-r,f-s,r-s,result["filtered"][1]))
    return [(round(min(x),2),round(median(x),2),round(max(x),2),sum(v>0 for v in x))
            for x in zip(*gaps)]


def omit_year(history,year,fee):
    """Remove each complete 21-session return touching the year. Retain cost per original trade."""
    neutral = [(a,b,p,{k:1. for k in g} if year in (a[:4],b[:4]) else g)
               for a,b,p,g in history]
    return schedules(neutral,fee)[1]


if __name__=="__main__":
    from analysis.breadth_replay import inputs, windows
    history = list(windows(*inputs()))
    for a,b in [("2016","2026"),("2016","2021"),("2022","2026")]:
        subset = [r for r in history if a<=r[0][:4]<=r[1][:4]<=b]
        print(a,b,compare(subset),compare(subset,63))
        for fee in (10,30):
            print(fee,schedules(subset,fee))
    for year in range(2022,2027):
        print(year,[omit_year(subset,str(year),fee) for fee in (10,30)])
