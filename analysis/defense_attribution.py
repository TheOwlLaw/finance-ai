"""Separate cash, wait time, sector performance, spread and modeled fees."""
from math import isclose
from statistics import mean
from analysis.defense_timing import BASE, LATE, Path, historical, n, times


def decompose(a,b,raw,opening,expected):
    def mid(q):
        return (q["ap"]+q["bp"])/2
    result = n.replay(["ITA"],a,b,raw)
    if result["gap_pp"] is None:
        raise ValueError("Unscored observation")
    first,last = raw["first"],raw["last"]
    spy = mid(last["SPY"])/mid(opening["SPY"])
    wait = skipped = sector = spread = fees = net = 0.
    if result["entered"]:
        reference = mid(last["SPY"])/mid(first["SPY"])
        gross = mid(last["ITA"])/mid(first["ITA"])
        crossed = last["ITA"]["bp"]/first["ITA"]["ap"]
        wait = reference-spy
        sector = gross-reference
        spread = crossed-gross
        fees = crossed*(.999/1.001-1)
        net = crossed*.999/1.001-1
    else:
        skipped = 1-spy
    delta = wait+skipped+sector+spread+fees
    if not isclose(delta*100,expected,abs_tol=1e-8) or not isclose(delta,net-(spy-1),abs_tol=1e-9):
        raise ValueError("Does not reconcile to fixed start")
    return dict(entered=bool(result["entered"]),skipped=100*skipped,wait=100*wait,
                sector=100*sector,spread=100*spread,fees=100*fees,net=100*net,
                spy=100*(spy-1),excess=100*delta)


def breakdown(rows):
    if not rows:
        return None
    result = {k:mean(r[k] for r in rows) for k in rows[0] if k!="entered"}
    result.update(count=len(rows),entered=sum(r["entered"] for r in rows),
                  positive=sum(r["net"]>0 for r in rows))
    if len(rows)>1:
        result["net_without_best"] = (sum(r["net"] for r in rows)-max(r["net"] for r in rows))/(len(rows)-1)
        result["first_half"] = mean(r["net"] for r in rows[:len(rows)//2])
        result["second_half"] = mean(r["net"] for r in rows[len(rows)//2:])
        # Shift the whole rejection sequence, retaining its clustering and frequency.
        shifts = [mean(-rows[(i+j)%len(rows)]["spy"] if not r["entered"] else 0.
                       for i,r in enumerate(rows)) for j in range(1,len(rows))]
        result["shift_avg"] = mean(shifts)
        result["shifts_at_least"] = sum(v>=result["skipped"]-1e-10 for v in shifts)
    return result


def report(root,pairs=None):
    pairs = historical(root) if pairs is None else pairs
    days = n.load(root/BASE/"plan.json")["days"]
    rows = [[],[]]
    for day,(_,_,fixed) in zip(days,pairs,strict=True):
        if fixed is None:
            continue
        name = day["date"]+".json"
        old = n.load(root/BASE/name)
        saved = n.load(root/LATE/name)
        if saved["pin"]!=n.digest(old) or old["day"]!=day:
            raise ValueError("Changed control")
        raw = old["raw"]
        a,b = times(day)
        for i,first in enumerate((raw["first"],saved["quotes"])):
            rows[i].append(decompose(a+i*25*n.MIN,b,dict(first=first,last=raw["last"]),raw["first"],fixed[i]))
    return [breakdown(group) for group in rows]


if __name__=="__main__":
    for row in report(Path.cwd()):
        print(row)
