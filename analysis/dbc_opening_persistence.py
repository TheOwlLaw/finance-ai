"""Does early DBC relative strength persist after a delayed observation?"""
from statistics import mean, median
from analysis.dbc_premarket import ROOT, MIN, stamp, index, relative, FUNDS, load


def move(bars, start, end):
    if all(t in bars[s] for t in (start, end) for s in FUNDS):
        return relative(bars, start, end, "o")
    return None


def smoothed(bars, start):
    # Compare the same offsets in both five-minute windows for both funds.
    times = [start+i*MIN for i in range(1,6)
             if all(start+(i+j)*MIN in bars[s] for s in FUNDS for j in (0,20))]
    if len(times)<3:
        return None
    return mean(relative(bars,t,t+20*MIN,"o") for t in times)


def session(bars, day, smooth=False):
    start = stamp(day, "open")
    early = smoothed(bars,start) if smooth else move(bars, start+5*MIN, start+25*MIN)
    later = move(bars, start+60*MIN, stamp(day, "close")-10*MIN)
    return early, later


def sample(folder,smooth=False):
    seen = set()
    for path in sorted(folder.glob("*.json")):
        saved = load(path)
        bars = index(saved["data"])
        block = []
        for day in saved["sessions"]:
            if day["date"] in seen:
                raise ValueError("Repeated session")
            seen.add(day["date"])
            block.append(session(bars, day, smooth))
        yield block


def contrast(block):
    up = [y for x,y in block if x is not None and x>0 and y is not None]
    down = [y for x,y in block if x is not None and x<0 and y is not None]
    return mean(up)-mean(down) if up and down else None


def describe(blocks):
    rows = [r for b in blocks for r in b]
    print("sessions", len(rows), "signals", sum(bool(x) for x,y in rows))
    for sign in (1,-1):
        values = [y for x,y in rows if x and sign*x>0 and y is not None]
        if values:
            print(sign,len(values),mean(values),median(values),sum(v>0 for v in values))
    gaps = [v for b in blocks if (v:=contrast(b)) is not None]
    omitted = [contrast([r for j,b in enumerate(blocks) if i!=j for r in b])
               for i in range(len(blocks))]
    print("up minus down",contrast(rows),"positive periods",sum(g>0 for g in gaps),len(gaps))
    if omitted and None not in omitted:
        print("omit one period",min(omitted),max(omitted))


if __name__=="__main__":
    for folder in (ROOT,ROOT.with_name("dbc-overnight-unselected")):
        print(folder)
        for smooth in (False,True):
            print("smoothed",smooth)
            describe(list(sample(folder,smooth)))
