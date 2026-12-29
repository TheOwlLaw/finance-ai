"""Replay one-session DBC warnings during the actual rotation rule. Research only."""
from math import prod
from statistics import median
from analysis.dbc_peer_move import np, ALL, Path, panel, load, study
from analysis.dbc_context import read, choose_target


def factors(dbc, spy, bps):
    """End wealth relative to holding DBC for an existing position."""
    fee = (1-bps/10000)/(1+bps/10000)
    return fee/dbc, fee**2*spy/dbc


def break_even(net_pct, count, pairs):
    """Per-fill basis points where the gross compounded advantage vanishes."""
    if count<=0 or pairs not in (1,2) or net_pct<=-100:
        raise ValueError("Invalid trade sample")
    ratio = (1+net_pct/100)**(1/(count*pairs))
    return 10000*(ratio-1)/(ratio+1)


def warnings(days, picks, flags, bars, step):
    held = None
    for i,day in enumerate(days):
        previous = held
        if i%step==0:
            held = picks[day]
        if held==previous=="DBC" and day in flags:
            def growth(name):
                row = bars[name][day]
                return row["c"]/row["o"]
            yield day,growth("DBC"),growth("SPY")


def compare(days, picks, flags, bars, step, bps):
    for offset in range(step):
        events = list(warnings(days[offset:],picks,flags,bars,step))
        ratios = [factors(d,s,bps) for _,d,s in events]
        yield len(events),*(100*(prod(row[k] for row in ratios)-1) for k in (0,1))


def inputs():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    names = strategy["symbols"]
    folder = Path("research_runs/commodity-breadth")
    raw = load(folder/"dec29.json")["daily"] | load(folder/"rotation.json")["daily"]
    bars = panel(raw,set(names).union(ALL))
    days = list(bars["SPY"])
    if any(list(v)!=days for v in bars.values()):
        raise ValueError("Misaligned sessions")
    moves = np.array([[100*(bars[s][t]["c"]/bars[s][t]["o"]-1)
                       for s in ALL] for t in days])
    weak = {date for date,z,_ in study(days,moves) if z<=-1}
    flags = {t for t in days if t[:10] in weak}
    n = strategy["lookback"]
    picks = {days[i]:choose_target({s:[bars[s][t]["c"] for t in days[i-n-1:i]]
                                    for s in names},strategy) for i in range(n+1,len(days))}
    step = strategy["rebalance_sessions"]
    return picks,flags,bars,step


def main():
    picks,flags,bars,step = inputs()
    for start,end in [("2016","2022"),("2022","2027")]:
        grid = [t for t in picks if start<=t<end]
        unique = {day for j in range(step) for day,_,_ in warnings(grid[j:],picks,flags,bars,step)}
        print(grid[0],grid[-1],"unique",len(unique))
        for fee in (0,10,30):
            counts,cash,spy = zip(*compare(grid,picks,flags,bars,step,fee))
            if fee==0:
                print("median break-even bps",[
                    round(median(break_even(x,c,k) for x,c in zip(v,counts)),3)
                    for k,v in enumerate((cash,spy),1)])
            print(fee,median(counts),[(round(median(v),3),sum(x>0 for x in v)) for v in (cash,spy)])


if __name__=="__main__":
    main()
