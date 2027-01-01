"""Exploratory 8-K Item 5.02 event study. Current cached issuer universe only."""
from bisect import bisect_left
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path
from statistics import mean, median
import json
import re

from analysis import delayed_news as n
from finance_ai.leadership_forward import stamp, NY

ROOT = Path("research_runs/officer-study-v1")
START, END = "2024-12-01", "2026-12-23"


def signals(doc, opens):
    names = doc["tickers"]
    if len(names)!=1 or not re.fullmatch("[A-Z]{1,5}",names[0]) or names[0]=="SPY":
        return
    r = doc["filings"]["recent"]
    for form, items, at in zip(r["form"],r["items"],r["acceptanceDateTime"],strict=True):
        codes = set(items.split(","))
        if form!="8-K" or "5.02" not in codes or codes-{"5.02","9.01"}:
            continue
        if not "2025" <= at < "2027":
            continue
        i = bisect_left(opens,n.parse_timestamp(at)+60*n.MIN)
        if 5 <= i < len(opens):
            yield names[0],i


def history(market, names):
    for j in range(0,len(names),10):
        batch = names[j:j+10]
        path = ROOT/("-".join(batch)+".json")
        if not path.exists():
            n.publish(path,market.daily_bars_batch(batch,START,END+"T23:59:59Z"))
        for name, rows in n.load(path).items():
            prices = {}
            for row in rows:
                day = n.parse_timestamp(row["t"]).astimezone(NY).date().isoformat()
                if day in prices or not all(isfinite(row[k]) and row[k]>0 for k in ("c","o")):
                    raise ValueError("Bad daily bar")
                prices[day] = 100*(row["c"]/row["o"]-1)
            yield name,prices


def summarize(events, dates, prices):
    groups = defaultdict(lambda:defaultdict(list))
    missing = Counter()
    spy = prices["SPY"]
    for name,i in sorted(events):
        d,p = dates[i],dates[i-5]
        stock = prices[name]
        if any(t not in data for t in [d,p] for data in (stock,spy)):
            missing[d[:4]]+=1
            continue
        groups[d[:4]][d].append((stock[d]-spy[d],stock[p]-spy[p]))
    for year,days in sorted(groups.items()):
        pairs = [(mean(a),mean(b)) for a,b in (zip(*rows) for rows in days.values())]
        moves = [a for a,b in pairs]
        yield dict(year=year,events=sum(map(len,days.values())),missing=missing[year],
                   days=len(days),mean_pp=round(mean(moves),4),median_pp=round(median(moves),4),
                   wins=sum(x>0 for x in moves),prior_pp=round(mean(b for a,b in pairs),4),
                   change_pp=round(mean(a-b for a,b in pairs),4))


if __name__=="__main__":
    broker,market = n.clients()
    if market.feed!="sip":
        raise ValueError("SIP required")
    cal = broker.calendar(START,END)
    opens = [stamp(day,"open") for day in cal]
    events = set()
    accessions = set()
    for path in Path("data/corporate_filings").rglob("*.json"):
        doc = json.loads(path.read_bytes())
        r = doc["filings"]["recent"]
        accessions.update(a for a,f,c,t in zip(r["accessionNumber"],r["form"],r["items"],
                                            r["acceptanceDateTime"],strict=True)
                          if f=="8-K" and "5.02" in c.split(",") and t>="2025")
        events.update(signals(doc,opens))
    print("Unique filings before screening",len(accessions))
    names = sorted({"SPY"}|{name for name,i in events})
    print(len(events),len(names)-1,flush=True)
    prices = dict(history(market,names))
    dates = [day["date"] for day in cal]
    for row in summarize(events,dates,prices):
        print(row)
    ranges = defaultdict(list)
    for omit in set(names)-{"SPY"}:
        for row in summarize({e for e in events if e[0]!=omit},dates,prices):
            ranges[row["year"]].append(row["mean_pp"])
    for year,values in ranges.items():
        print(year,"leave-one-issuer-out range",min(values),max(values))
