"""Five-session sector breadth votes with continuous overnight exposure."""
from statistics import median
from math import log, isclose
from analysis.afternoon_hold import historical, replay
from analysis.breadth_earlier import earlier


def schedule(rows,phase,vote):
    if phase not in range(5) or len(rows)<9:
        raise ValueError("Invalid phase or sample")
    held = None
    for i in range(4+phase,len(rows)):
        if (i-4-phase)%5==0:
            picks = [r["target"] for r in rows[i-4:i+1]]
            if set(picks)-{"RSP","QQQ"}:
                raise ValueError("Invalid pick")
            held = ("RSP" if picks.count("RSP")>=3 else "QQQ") if vote else picks[-1]
        yield dict(rows[i],target=held)


def decompose(schedule,fee,active,spy):
    # Accumulate log relative growth at midpoints. Reconcile execution separately.
    def mid(pair,s):
        return (pair[s]["bid"]+pair[s]["ask"])/2
    def move(a,b,s):
        return log(mid(b,s)/mid(a,s))-log(mid(b,"SPY")/mid(a,"SPY"))
    intraday = between = spread = 0.
    previous = None
    for r in schedule:
        symbol = r["target"]
        entry = r["entry"]
        if previous:
            held = previous["target"]
            between += move(previous["exit"],entry,held)
            if held!=symbol:
                spread += log(entry[held]["bid"]/mid(entry,held))+log(mid(entry,symbol)/entry[symbol]["ask"])
        else:
            spread += log(mid(entry,symbol)/entry[symbol]["ask"])-log(mid(entry,"SPY")/entry["SPY"]["ask"])
        intraday += move(entry,r["exit"],symbol)
        previous = r
    end = previous["exit"]
    spread += log(end[symbol]["bid"]/mid(end,symbol))-log(end["SPY"]["bid"]/mid(end,"SPY"))
    costs = (active["fills"]-spy["fills"])/2*log((10000-fee)/(10000+fee))
    actual = log((100+active["return_pct"])/(100+spy["return_pct"]))
    if not isclose(actual,intraday+between+spread+costs,abs_tol=1e-10):
        raise ValueError("Mismatch in relative wealth")
    return dict(afternoon=100*intraday,between=100*between,spread=100*spread,fees=100*costs)


def evaluate(rows,fee):
    replay(rows,fee)
    for phase in range(5):
        def run(vote):
            return {r["policy"]:r for r in replay(list(schedule(rows,phase,vote)),fee)}
        books = run(True)
        active = books["Hold until change"]
        last = run(False)["Hold until change"]
        result = dict(phase=phase,fills=active["fills"],net=active["return_pct"],
                      latest=active["return_pct"]-last["return_pct"])
        for s in ("SPY","RSP","QQQ"):
            result[s] = active["return_pct"]-books[s]["return_pct"]
        yield dict(result,**decompose(list(schedule(rows,phase,True)),fee,active,books["SPY"]))


if __name__=="__main__":
    a,b = list(earlier()),historical()
    for sample in (a,b,a+b):
        for fee in (0,10,30):
            rows = list(evaluate(sample,fee))
            print(len(sample),sample[0]["day"],fee,
                  {k:round(median(r[k] for r in rows),3) for k in rows[0] if k!="phase"},
                  [sum(r[k]>0 for r in rows) for k in ("SPY","RSP","QQQ","latest")])
