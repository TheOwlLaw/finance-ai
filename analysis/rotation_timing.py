"""Compare each rotation to date shifts with identical fund counts and transaction costs."""
from math import log, prod
from statistics import mean, median

from analysis.relative_leader import early, recent, read, schedule


def fills(orders):
    buys = sells = 0
    previous = None
    for symbol in orders:
        if previous != symbol:
            buys += symbol is not None
            sells += previous is not None
        previous = symbol
    return buys, sells + (previous is not None)


def controls(orders):
    original = fills(orders)
    seen = {tuple(orders)}
    for i in range(1,len(orders)):
        shifted = tuple(orders[i:] + orders[:i])
        if shifted not in seen and fills(shifted) == original:
            seen.add(shifted)
            yield shifted


def ratio(i, s, sample, bars, step):
    if s is None:
        return 1.
    j = (i+1)*step
    end = bars[s][sample[j]]["o"] if j < len(sample) else bars[s][sample[-1]]["c"]
    return end/bars[s][sample[i*step]]["o"]


def attribution(orders, sample, bars, step):
    """Annualized log-return contributions versus mean shifted log wealth."""
    shifted = list(controls(orders))
    if not shifted:
        raise ValueError("No comparable shifts")
    def exposure(book):
        return [100*252/len(sample)*log(ratio(i,s,sample,bars,step)) for i,s in enumerate(book)]
    def split(book):
        moves = exposure(book)
        metals = sum(v for v,s in zip(moves,book) if s in ("GLD","DBC"))
        return metals, sum(moves)-metals
    actual = split(orders)
    return tuple(a-mean(group) for a,group in zip(actual,zip(*(split(c) for c in shifted))))


def annual(orders, sample, bars, step, fee):
    if len(sample) != len(orders)*step or not orders or not 0 <= fee < 10000:
        raise ValueError("Need full blocks and valid transaction costs")
    buys, sells = fills(orders)
    gross = prod(ratio(i,s,sample,bars,step) for i,s in enumerate(orders))
    net = gross*(1-fee/10000)**sells/(1+fee/10000)**buys
    return 100*(net**(252/len(sample))-1)


def compare(grid, bars, picks, step, index, fee=10):
    rows = []
    for offset in range(step):
        sample = grid[offset:offset+step*((len(grid)-offset)//step)]
        orders = [picks[d][index] for d in sample[::step]]
        observed = annual(orders, sample, bars, step, fee)
        other = [annual(c,sample,bars,step,fee) for c in controls(orders)]
        if not other:
            continue
        rows.append((observed-median(other),sum(x < observed-1e-10 for x in other)/len(other),
                     len(other),observed-annual(["SPY"]*len(orders),sample,bars,step,fee),
                     *attribution(orders,sample,bars,step)))
    if not rows:
        return dict(usable=0)
    return dict(usable=len(rows), ahead=sum(r[0]>1e-10 for r in rows),
                **{key:round(median(col),3) for key,col in
                   zip(("timing_pp","fraction_beaten","controls","spy_pp","commodity_log","other_log"),zip(*rows))})


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        picks = dict(schedule(days,bars,strategy))
        for first, end in [("2007","2012"),("2012","2017"),("2017","2022"),("2022","2027")]:
            grid = [d for d in picks if first <= d < end]
            if grid:
                for index,name in enumerate(("original","relative")):
                    print(first,name,compare(grid,bars,picks,21,index),flush=True)
