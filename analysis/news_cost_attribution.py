"""Attribute lead and lag outcomes to midpoint moves, spreads and simulated fees."""
from statistics import mean
from analysis.news_filter_controls import SAMPLES, n, rows


def paired(data, names, offset):
    for d in data:
        first,last = (d["quotes"][k] for k in ("first","last"))
        def midpoint(s):
            return (last[s]["ap"]+last[s]["bp"])/(first[s]["ap"]+first[s]["bp"])
        for r in rows([d],names,offset):
            if r["Status"]!="Measured":
                continue
            s = r["Ticker"]
            spy = midpoint("SPY")
            yield (r["Session"],r["Signal (pp)"],100*(midpoint(s)-spy),
                   100*(last[s]["bp"]/first[s]["ap"]-spy),r["Stock net vs SPY (pp)"])


def evaluate(points,sign):
    by_day = {}
    universe = {}
    count = 0
    for day,x,gross,cross,net in points:
        selected = sign*x>.20
        count += selected
        universe.setdefault(day,[]).append((selected,net))
        by_day.setdefault(day,[]).append((gross,cross,net) if selected else (0,0,0))
    if not by_day:
        return None
    daily = [tuple(map(mean,zip(*block))) for block in by_day.values()]
    gross,cross,net = map(mean,zip(*daily))
    baseline = mean(mean(v for _,v in block)*mean(k for k,_ in block)
                    for block in universe.values())
    mixed = sum(0<sum(k for k,_ in block)<len(block) for block in universe.values())
    return dict(mixed=mixed,selection=net-baseline if mixed else None,days=len(daily),picks=count,gross=gross,cross=cross,net=net,
                positive=sum(v>0 for _,_,v in daily),negative=sum(v<0 for _,_,v in daily))


if __name__=="__main__":
    for folder,names,offset,pin in SAMPLES:
        data = [n.load(p) for p in sorted(folder.glob("*.json"))]
        if n.digest(data)!=pin:
            raise ValueError("Changed archive")
        points = list(paired(data,names,offset))
        for sign in (1,-1):
            print(folder.name,sign,evaluate(points,sign))
