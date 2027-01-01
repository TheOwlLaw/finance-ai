"""Historical execution sensitivity only. Keep rejected allocations in cash."""
from datetime import timedelta
from statistics import mean
from finance_ai.timeutils import parse_timestamp
from analysis.form4_midmorning import latest, normalize, point_reason
from analysis.purchase_window import sample, clients, load, store, stamp, daily_prices, gaps


def evaluate(names, entry, exit_time, first, last):
    checks = {s:point_reason(first,s,entry) for s in names}
    eligible = [s for s in names if checks[s]=="pass"]
    failed = {s:point_reason(last,s,exit_time) for s in eligible}
    failed = {s:r for s,r in failed.items() if r!="pass"}
    result = dict(rejected={s:r for s,r in checks.items() if r!="pass"},
                  exit_issues=failed, entered=len(eligible), gap_pp=None)
    if failed or point_reason(first,"SPY",entry)!="pass" or point_reason(last,"SPY",exit_time)!="pass":
        return result
    def mid(q):
        return (q["ask"]+q["bid"])/2
    spy = mid(last["SPY"])/mid(first["SPY"])
    def gap(cross):
        def growth(s):
            if s not in eligible:
                return 1
            ratio = last[s]["bid"]/first[s]["ask"] if cross else mid(last[s])/mid(first[s])
            return ratio*.999/1.001
        return 100*(mean(map(growth,names))-spy)
    return dict(result,gap_pp=gap(True),mid_pp=gap(False))


def bar_comparison(day, names, minutes, prices, rejected):
    scores = gaps(day,names,minutes,prices)
    if any(7 not in scores[s] for s in names):
        raise ValueError("Missing minute seven")
    # Use the same time-aligned SPY return as the stock gaps.
    spy_open = next(float(b["o"]) for b in minutes["SPY"] if
                    parse_timestamp(b["t"]) == stamp(day,"open")+timedelta(minutes=7))
    cash = 100*(1-prices["SPY"][day["date"]]["c"]/spy_open)
    return dict(all_pp=mean(scores[s][7] for s in names),
                filtered_pp=mean(cash if s in rejected else scores[s][7] for s in names))


def snapshot(root, key, market, names, t):
    path = root/("quotes-"+key+t.strftime("-%Y%m%d-%H%M%S.json"))
    if not path.exists():
        store(path,dict(time=t.isoformat(),names=names,quotes=latest(market,t,names)))
    data = load(path)
    if data["names"]!=names or data["time"]!=t.isoformat():
        raise ValueError("Quote sample changed")
    return {s:normalize(data["quotes"].get(s)) for s in names+["SPY"]}


def run():
    root,key,source,groups = sample()
    market = clients()[1]
    results = []
    for day in source["calendar"]:
        date = day["date"]
        if date not in groups:
            continue
        names = sorted(groups[date])
        entry = stamp(day,"open")+timedelta(minutes=7)
        end = stamp(day,"close")-timedelta(seconds=5)
        def point(t):
            return snapshot(root, key, market, names, t)
        result = evaluate(names,entry,end,point(entry),point(end))
        prices = {s:daily_prices(v) for s,v in source["raw"].items()}
        minutes = load(root/("window-"+key+"-"+date+".json"))["minutes"]
        result.update(bar_comparison(day,names,minutes,prices,result["rejected"]))
        print(date,result,flush=True)
        results.append(result)
    if all(r["gap_pp"] is not None for r in results):
        print("Mean pp",{k:mean(r[k] for r in results) for k in ("all_pp","filtered_pp","mid_pp","gap_pp")})


if __name__ == "__main__":
    run()
