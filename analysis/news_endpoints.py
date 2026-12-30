"""December 29 exploratory sensitivity. No changes to strict paired news scores."""
from math import isfinite
from analysis import delayed_news as n
from analysis.tagged_outcome import FILE, partition, CLOSE
from analysis.statement_replay import score

ROOT = FILE.parent/"endpoint-quotes"


def strength(raw, symbol, start):
    def move(name):
        prices = {}
        for bar in raw[name]:
            t = n.parse_timestamp(bar["t"])
            if t in prices or t<start or t>start+36*n.MIN:
                raise ValueError("Invalid minute sequence")
            prices[t] = bar["o"]
        a,b = (prices.get(start+i*n.MIN) for i in (0,5))
        if any(v is None or not isfinite(v) or v<=0 for v in (a,b)):
            raise ValueError("Missing price endpoint")
        return b/a-1
    return 100*(move(symbol)-move("SPY"))


def run():
    saved = n.load(FILE.with_name("continuation-partial.json"))
    rows,gaps = partition(saved["pairs"],saved["raw"])
    if rows!=saved["rows"] or gaps!=saved["gaps"]:
        raise ValueError("Archive changed")
    _,market = n.clients()
    for symbol,item in saved["pairs"].items():
        key = item["trader"]
        t = n.parse_timestamp(key)
        x = strength(saved["raw"][key],symbol,t)
        entry,end = t+22*n.MIN,t+52*n.MIN
        if end>=CLOSE:
            print(symbol,"late")
            continue
        path = ROOT/(symbol+entry.strftime("-%Y%m%d-%H%M.json"))
        if not path.exists():
            n.publish(path,[n.latest(market,v,[symbol]) for v in (entry,end)])
        result = score(symbol,(entry,end),n.load(path))
        print(symbol,round(x,4),symbol if x>0 else "SPY",result,flush=True)


if __name__=="__main__":
    run()
