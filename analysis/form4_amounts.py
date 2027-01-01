"""Within-session comparison of reported direct purchases. No order path."""
from itertools import combinations
from pathlib import Path
from statistics import mean,median
import re
from analysis.form4_rejected_moves import ROOT,load,review,score,parse_timestamp
from finance_ai.form4_daily import ROOT as FIRST,LAST,register
from finance_ai.insider_experiment import daily_prices
from finance_ai.form4_intake import ROOT as INTAKE,LINK,screen


def amounts(root,snapshot,names):
    totals = {}
    seen = set()
    for name in names:
        issuers = set()
        filings = []
        for key,time in snapshot["picks"][name].items():
            if not re.fullmatch("[0-9]{18}",key) or key in seen:
                raise ValueError("Bad filing reference")
            seen.add(key)
            item = load(root/INTAKE/(key+".json"))
            link = LINK.fullmatch(item["url"])
            value = screen(item["result"],item["published"])
            if (not link or link[2]!=key or item["result"]["symbol"]!=name or
                    item["checked"]!=time or value<=0 or
                    not parse_timestamp(item["published"])<=parse_timestamp(time)<=parse_timestamp(snapshot["checked"])):
                raise ValueError("Inconsistent filing")
            issuers.add(int(link[1]))
            filings.append(value)
        if len(issuers)!=1:
            raise ValueError("Ambiguous issuer")
        totals[name] = (sum(filings),max(filings))
    return totals


def compare(values,gaps):
    if set(values)!=set(gaps) or not values:
        raise ValueError("Unmatched observations")
    # Set groups before examining price coverage. Do not replace missing stocks.
    cutoff = median(values.values())
    high = [gaps[s] for s,v in values.items() if v>cutoff and gaps[s] is not None]
    low = [gaps[s] for s,v in values.items() if v<cutoff and gaps[s] is not None]
    wins = losses = missing = 0
    for a,b in combinations(values,2):
        if values[a]==values[b]:
            continue
        if gaps[a] is None or gaps[b] is None:
            missing += 1
            continue
        diff = gaps[a]-gaps[b]
        if abs(diff)>1e-9:
            if (diff>0)==(values[a]>values[b]):
                wins += 1
            else:
                losses += 1
    return dict(wins=wins,losses=losses,missing=missing,high=mean(high) if high else None,
                low=mean(low) if low else None)


def contrast(values, outcomes):
    raw = compare(values, {s:r["gap"] for s,r in outcomes.items()})
    adjusted = compare(values, {s:r["change"] for s,r in outcomes.items()})
    def spread(row):
        if row["high"] is not None and row["low"] is not None:
            return row["high"] - row["low"]
    # Missing pairs may share a stock. These conservative bounds need
    # no independence assumption and may be wider than attainable.
    margin = raw["wins"] - raw["losses"]
    return dict(**raw, spread=spread(raw), adjusted=spread(adjusted),
                min_margin=margin-raw["missing"], max_margin=margin+raw["missing"])


def audit(root):
    results = []
    for row in review(root):
        day = row["date"]
        file = day+".json"
        path = root/LAST/file
        call = load(path if path.exists() else root/FIRST/file)
        snapshot = call["screen"]
        if call["day"]["date"]!=day or register(snapshot,call["day"],parse_timestamp(call["captured"]))!=call:
            raise ValueError("Invalid registration")
        saved = load(root/ROOT/file)
        names = saved["names"]
        if len(names)<2:
            continue
        values = amounts(root,snapshot,names)
        prior = sorted(daily_prices(saved["raw"]["SPY"]))[:-1]
        outcomes = {s:score(day,prior,[s],saved["raw"]) for s in names}
        for i,label in enumerate(("Total","Largest filing")):
            results.append(dict(day=day,method=label,**contrast({s:v[i] for s,v in values.items()},outcomes)))
    return results


if __name__=="__main__":
    print(audit(Path.cwd()))
