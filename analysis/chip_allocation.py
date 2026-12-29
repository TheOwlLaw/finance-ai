"""Set six-stock sector weight before entry. No exit-based constituent selection."""
from statistics import mean
from analysis.chip_exits import SAMPLES, BASE, n, sleep

NAMES = SAMPLES[1][1]


def sessions(index):
    folder,_,offset,pin = SAMPLES[index]
    data = [n.load(p) for p in sorted(folder.glob("*.json"))]
    if n.digest(data)!=pin:
        raise ValueError("Changed calendar")
    for d in data:
        day = d["day"]
        filename = day["date"]+".json"
        saved = n.load(BASE/filename if index else BASE/"earlier-six"/filename)
        if saved["day"]!=day or saved["names"]!=NAMES:
            raise ValueError("Session mismatch")
        if index:
            yield day,d["bars"],d["quotes"]["first"],saved["last"]
        else:
            yield day,saved["bars"],saved["raw"]["entry"],saved["raw"]["long"]


def allocation(bars,start):
    return mean(round(n.signal(bars,s,start),4)<-.20 for s in NAMES)


def evaluate(day,bars,first,last,market=None):
    start = n.stamp(day,"open")+4*n.MIN
    entry = start+50*n.MIN
    weight = allocation(bars,start)
    for delay in range(4):
        end = n.stamp(day,"close")-(10-delay)*n.MIN
        if delay:
            path = BASE/"retry"/(day["date"]+f"-{delay}.json")
            if not path.exists() and market is not None:
                sleep(1)
                n.publish(path,dict(at=end.isoformat(),quotes=n.latest(market,end,NAMES)))
            saved = n.load(path)
            if saved["at"]!=end.isoformat():
                raise ValueError("Changed exit")
            last = saved["quotes"]
        result = n.replay(NAMES,entry,end,dict(first=first,last=last))
        if result["gap_pp"] is not None:
            break
    return dict(day=day["date"],weight=weight,delay=delay,**result)


def summary(rows):
    valid = [r for r in rows if r["gap_pp"] is not None]
    result = dict(total=len(rows),scored=len(valid),retries=sum(r["delay"]>0 for r in rows),
                  rejected=sum(len(r["rejected"]) for r in rows))
    if not valid:
        return result
    def metrics(block):
        basket = mean(r["gap_pp"] for r in block)
        w = mean(r["weight"] for r in block)
        net = mean(r["weight"]*r["gap_pp"] for r in block)
        return net,net-w*basket
    net,timing = metrics(valid)
    if len(valid)==len(rows) and len(valid)>1:
        rotations = [mean(r["weight"]*valid[(i+k)%len(valid)]["gap_pp"]
                          for i,r in enumerate(valid)) for k in range(1,len(valid))]
        result["shifts_matching_or_better"] = sum(v>=net for v in rotations)
        result["shifts"] = len(rotations)
    if len(valid)>1:
        result["omit"] = [(min(v),max(v)) for v in zip(*(metrics(valid[:i]+valid[i+1:]) for i in range(len(valid))))]
    return dict(result,net=net,timing=timing,constant=net-timing,weight=mean(r["weight"] for r in valid))


if __name__=="__main__":
    import sys
    market = n.clients()[1] if "--capture" in sys.argv else None
    for index in (0,1):
        rows = [evaluate(*args,market) for args in sessions(index)]
        print(index,summary(rows),flush=True)
