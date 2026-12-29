"""Exploratory, paired first-hour outcomes for additional company mentions."""
from datetime import datetime, timezone
from pathlib import Path
from analysis.statement_companies import report, search
from analysis.delayed_news import clients, publish, load, MIN, stamp
from analysis.purchase_quotes import latest, normalize, point_reason

BASE = Path("research_runs/statement-replay-v1")


def windows(mentions, calendar):
    used = set()
    for item in sorted(mentions,key=lambda m:m["First saved (UTC)"]):
        receipt = datetime.fromisoformat(item["First saved (UTC)"]).replace(tzinfo=timezone.utc)
        # Advance to the next minute to cover truncated receipt fractions.
        ready = receipt.replace(second=0,microsecond=0)+16*MIN
        for day in calendar:
            opening = stamp(day,"open")
            entry = max(opening+5*MIN,ready.astimezone(opening.tzinfo))
            if entry+60*MIN>=stamp(day,"close"):
                continue
            for symbol in item["Ticker"].split(", "):
                key = day["date"],symbol
                if key not in used:
                    used.add(key)
                    yield symbol,entry,entry+60*MIN
            break


def score(symbol, times, samples):
    pairs = []
    for when,sample in zip(times,samples,strict=True):
        pair = {s:normalize(sample.get(s)) for s in (symbol,"SPY")}
        reason = point_reason(pair,symbol,when)
        if reason!="pass":
            return {"Status":("Exit " if pairs else "Entry ")+reason}
        pairs.append(pair)
    start,end = pairs
    def gain(s):
        return 100*(end[s]["bid"]/start[s]["ask"]*.999/1.001-1)
    stock,spy = gain(symbol),gain("SPY")
    return {"Status":"Measured","Stock (%)":round(stock,3),"SPY (%)":round(spy,3),
            "Gap (pp)":round(stock-spy,3)}


def outcomes(root, mentions, now, online=False):
    folder = root/BASE
    calendar = folder/"calendar.json"
    if online:
        broker,market = clients()
        if not calendar.exists():
            publish(calendar,broker.calendar("2026-12-29","2027-02-05"))
    if not calendar.exists():
        return []
    rows = []
    for s,t,u in windows(mentions,load(calendar)):
        row = {"Ticker":s,"Entry (ET)":t.strftime("%Y-%m-%d %H:%M"),"Status":"Pending"}
        rows.append(row)
        if now<u+16*MIN:
            continue
        path = folder/(s+t.strftime("-%Y%m%d-%H%M.json"))
        if online and not path.exists():
            publish(path,[latest(market,v,[s]) for v in (t,u)])
        if path.exists():
            row.update(score(s,(t,u),load(path)))
        else:
            row["Status"]="Awaiting quotes"
    return rows


if __name__=="__main__":
    now = search.utc_now()
    root = Path.cwd()
    for row in outcomes(root,report(root,now),now,True):
        print(row)
