"""Compare historical quotes to daily open/close simulations on the same trials."""
from math import isfinite
from statistics import mean, median
from analysis.selector_quotes import ROOT, trials, needs, load
from analysis.selector_entry import gaps


def value(schedule, end, prices, fee):
    balance = 1.
    held = None
    for day,target in [(d,schedule[d][0]) for d in sorted(schedule)]+[(end,None)]:
        if target == held:
            continue
        if held:
            balance *= prices[day][held]["bid"]*(1-fee/10000)
        if target:
            balance /= prices[day][target]["ask"]*(1+fee/10000)
        held = target
    return balance


def adjusted(quote, raw, bar):
    factor = bar["o"]/raw["o"]
    if not isfinite(factor) or factor<=0 or abs(bar["c"]/(raw["c"]*factor)-1)>.001:
        raise ValueError("Inconsistent adjustment")
    if not 0 < quote["bid"] <= quote["ask"] < float("inf"):
        raise ValueError("Invalid quote")
    return {side:quote[side]*factor for side in ("bid","ask")}


def replay():
    plan,bars,paths = trials()
    fee = plan["cost_bps_each_fill"]
    needed = needs(paths)
    raw = {s:load(ROOT/(s+".json")) for s in set.union(*needed.values())}
    prices = {}
    for day,names in needed.items():
        item = load(ROOT/(day+".json"))
        if "missing" in item:
            print(day,item["missing"])
            continue
        prices[day] = {s:adjusted(item["quotes"][s],raw[s][day],bars[s][day]) for s in names}
    mids = {d:{s:dict.fromkeys(("bid","ask"),mean(q.values())) for s,q in quotes.items()}
            for d,quotes in prices.items()}
    pairs = []
    spread_cost = []
    rows = []
    for days,schedule in paths:
        if not needs([(days,schedule)]).keys() <= prices.keys():
            continue
        def wealth(book):
            return value(book,days[-1],prices,fee)
        selector = wealth(schedule)
        spread_cost.append(10000*(value(schedule,days[-1],mids,fee)-selector))
        quoted = [100*(selector-wealth({days[0]:(s,False)})) for s in ("SPY","QQQ")]
        rows.append(dict(start=days[0],end=days[-1],SPY=quoted[0],QQQ=quoted[1]))
        pairs.append((gaps(days,bars,schedule,fee),quoted))
    return plan,len(paths),rows,pairs,spread_cost


def run():
    _,total,_,pairs,spread_cost = replay()
    print("matched",len(pairs),"of",total)
    if not pairs:
        return
    print("selector midpoint minus quoted (bp)",mean(spread_cost),median(spread_cost),max(spread_cost))
    for i,name in enumerate(("SPY","QQQ")):
        changes = [b[i]-a[i] for a,b in pairs]
        print(name,"original wins, quoted wins, ties, mean and median quoted gap, mean change, worst change")
        print(sum(a[i]>1e-9 for a,b in pairs),sum(b[i]>1e-9 for a,b in pairs),
              sum(abs(b[i])<=1e-9 for a,b in pairs),mean(b[i] for a,b in pairs),
              median(b[i] for a,b in pairs),mean(changes),min(changes))


if __name__=="__main__":
    run()
