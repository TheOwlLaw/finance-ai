from statistics import mean,median
from analysis.selector_increment import ROOT, EXTRA, setup, needs, load, parse_timestamp, adjusted, value


def aligned(quotes, plan):
    stamps = [parse_timestamp(q["time"]) for q in quotes.values()]
    return (max(stamps)-min(stamps)).total_seconds() <= plan["max_mark_skew_seconds"]


def report(retry=None):
    plan,bars,paths,momentum = setup()
    closes = {days[-1] for days,_ in paths}
    required = needs(paths)
    for day,names in needs(momentum).items():
        required.setdefault(day,set()).update(names)
    raw = {}
    prices = {}
    for day in sorted(required):
        names = required[day]
        merged = {}
        for folder in (ROOT,EXTRA):
            path = folder/(day+".json")
            if path.exists():
                record = load(path)
                if "missing" in record:
                    break
                merged.update(record["quotes"])
        if (merged.keys()!=names or not aligned(merged,plan)) and retry and day not in closes:
            merged = retry(day,names,plan)
        if merged.keys()!=names or not aligned(merged,plan):
            print("excluded",day)
            continue
        for symbol in names:
            if symbol not in raw:
                path = ROOT/(symbol+".json")
                raw[symbol] = load(path if path.exists() else EXTRA/path.name)
        prices[day] = {s:adjusted(merged[s],raw[s][day],bars[s][day]) for s in names}
    rows = []
    for (days,a),(_,b) in zip(paths,momentum,strict=True):
        if not (needs([(days,a)]).keys() | needs([(days,b)]).keys()) <= prices.keys():
            continue
        def run(book):
            return value(book,days[-1],prices,plan["cost_bps_each_fill"])
        spy = run({days[0]:("SPY",False)})
        rows.append((days[0],a!=b,100*(run(a)-spy),100*(run(b)-spy)))
    return rows


if __name__=="__main__":
    rows = report()
    for changed in (False,True):
        group = [r for r in rows if r[1]==changed]
        gaps = [a-b for _,_,a,b in group]
        if not gaps:
            continue
        print("wins vs SPY",sum(r[2]>1e-9 for r in group),sum(r[3]>1e-9 for r in group))
        if len(gaps)>1:
            print("mean without best relative trial",mean(sorted(gaps)[:-1]))
        print(changed,len(group),sum(x>1e-9 for x in gaps),mean(gaps),median(gaps),
              mean(r[2] for r in group),mean(r[3] for r in group))
    if not rows:
        raise SystemExit("No matched trials")
    print("overall",mean(r[2] for r in rows),mean(r[3] for r in rows))
    print("worst selector",min(rows,key=lambda r:r[2]))
    print("largest differences",min(rows,key=lambda r:r[2]-r[3]),max(rows,key=lambda r:r[2]-r[3]))
