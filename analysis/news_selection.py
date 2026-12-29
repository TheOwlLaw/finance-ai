"""Compare news picks with equally frequent stock choices at the same time."""
from math import isfinite
from statistics import mean
from analysis import delayed_news as n


def attribution(rows):
    groups = {}
    seen = set()
    for r in rows:
        if r["Status"] != "Measured":
            continue
        day, symbol = r["Session"], r["Ticker"]
        chosen = r["Pick"] == symbol
        net = r["Stock net vs SPY (pp)"]
        if ((day,symbol) in seen or symbol=="SPY" or r["Pick"] not in ("SPY",symbol)
                or not isfinite(net) or r["Pick net vs SPY (pp)"] != (net if chosen else 0)):
            raise ValueError("Inconsistent measured pick")
        seen.add((day,symbol))
        groups.setdefault((day,r["Start UTC"]),[]).append((chosen,net))
    if not groups:
        return None
    days = {}
    mixed = []
    for (day,_), block in groups.items():
        count = sum(chosen for chosen,_ in block)
        baseline = count/len(block)*mean(net for _,net in block)
        actual = mean(net if chosen else 0. for chosen,net in block)
        if 0<count<len(block):
            mixed.append(actual-baseline)
        days.setdefault(day,[]).extend([(actual,baseline)]*len(block))
    def avg(i):
        return mean(mean(item[i] for item in values) for values in days.values())
    actual, baseline = avg(0),avg(1)
    return dict(days=len(days),measured=len(seen),stocks=sum(c for b in groups.values() for c,_ in b),
                mixed=len(mixed),positive=sum(x>0 for x in mixed),actual=actual,
                baseline=baseline,selection=actual-baseline if mixed else None)


def historical():
    rows = []
    for path in sorted(n.ROOT.glob("*-signal.json")):
        saved = n.load(path.with_name(path.name.replace("-signal","")))
        symbol,t = saved["symbol"],n.parse_timestamp(saved["start"])
        x = n.signal(n.load(path),symbol,t)
        score = n.result(saved["raw"],symbol,t,x)
        if score["status"]=="measured":
            rows.append({"Session":t.date().isoformat(),"Ticker":symbol,"Status":"Measured",
                         "Start UTC":(t+50*n.MIN).strftime("%H:%M"),"Pick":symbol if x>0 else "SPY",
                         "Stock net vs SPY (pp)":score["stock_net_pp"],
                         "Pick net vs SPY (pp)":score["rule_pp"]})
    return attribution(rows)


if __name__=="__main__":
    print(historical())



def strong_pick(row):
    return row["Ticker"] if row["Signal (pp)"] > 0.20 else "SPY"


def stronger_leads(rows):
    """Fixed before the Dec 30 study. Use the published four-decimal signal."""
    original = attribution(rows)
    if not original:
        return None
    days = {}
    kept = 0
    for r in rows:
        if r["Status"] != "Measured":
            continue
        x = r["Signal (pp)"]
        stock = r["Pick"] == r["Ticker"]
        if not isfinite(x) or (x != 0 and (x > 0) != stock):
            raise ValueError("Inconsistent signal")
        keep = strong_pick(r) == r["Ticker"]
        kept += keep
        days.setdefault(r["Session"], []).append(
            (stock, keep, r["Pick net vs SPY (pp)"]))
    scores, controls = [], []
    mixed = 0
    for calls in days.values():
        count = sum(s for s, _, _ in calls)
        selected = sum(k for _, k, _ in calls)
        mixed += 0 < selected < count
        scores.append(mean(v if k else 0 for _, k, v in calls))
        controls.append(mean(v for _, _, v in calls) * selected / count if count else 0)
    score = mean(scores)
    return dict(score=score, kept=kept, delta=score-original["actual"], mixed=mixed,
                selection=score-mean(controls) if mixed else None)
