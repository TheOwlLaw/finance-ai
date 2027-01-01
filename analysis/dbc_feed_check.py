"""Retrospective DBC comparison at actual sample times. No live feed substitution."""
from bisect import bisect_left
from datetime import timedelta
from math import isfinite
from pathlib import Path
from time import sleep
from analysis.dbc_bid_watch import DIRECTORY, CLOSE
from analysis.dbc_gap_review import (MIN, bids, clients, digest, load, parse_timestamp,
    publish, utc_now, read_trial_snapshot, Settings, Database)

BASE = DIRECTORY/"sip"
START = CLOSE.replace(hour=18,minute=49)
SECOND = timedelta(seconds=1)


def pair(samples, quotes, plan):
    times = [parse_timestamp(q["t"]) for q in quotes]
    if times!=sorted(times):
        raise ValueError("Unordered quotes")
    rows = []
    for sample in samples:
        if "error" in sample:
            continue
        at = parse_timestamp(sample["sampled"])
        # Strictly earlier, since parsed timestamps only resolve microseconds.
        i = bisect_left(times,at)-1
        sip = None
        if i>=0 and at-times[i]<=plan["max_quote_age_seconds"]*SECOND:
            q = quotes[i]
            b,a = q["bp"],q["ap"]
            if (0<b<=a and isfinite(a) and q["bs"]>0 and q["as"]>0
                    and (a-b)*20000/(a+b)<=plan["max_spread_bps"]):
                sip = b
        iex = sample["bid"] if sample["accepted"] else None
        rows.append((iex,sip,sample["gap"]))
    return rows


def summary(rows):
    diffs = [abs(b-a)*100 for a,b,_ in rows if a and b]
    return dict(samples=len(rows),paired=len(diffs),same=sum(x==0 for x in diffs),
                max_cents=round(max(diffs),3) if diffs else None,
                sip_only=sum(a is None and b is not None for a,b,_ in rows),
                iex_only=sum(b is None and a is not None for a,b,_ in rows),
                gaps=sum(g for _,_,g in rows),
                extra_gap=sum(g and a is None and b is not None for a,b,g in rows))


def report(root,snap,now,market=None):
    rows = []
    start = START
    while start<CLOSE:
        end = min(start+(2 if start==START else 5)*MIN,CLOSE)
        if now<end+16*MIN:
            break
        path = root/BASE/(start.strftime("%H%M")+".json")
        if not path.exists() and market is not None:
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            files = sorted((root/DIRECTORY).glob("2026-*.json"))
            samples = [load(f) for f in files if start.strftime("%Y-%m-%dT%H%M")<=f.stem<end.strftime("%Y-%m-%dT%H%M")]
            samples = [s for s in samples if start<=parse_timestamp(s["sampled"])<end]
            quotes = list(bids(market,start-15*SECOND,end)) if samples else []
            publish(path,dict(start=start.isoformat(),end=end.isoformat(),samples=samples,
                              quotes=quotes,checked=utc_now().isoformat(),policy=digest(snap["plan"])))
        if not path.exists():
            break
        record = load(path)
        if (record["policy"]!=digest(snap["plan"]) or record["start"]!=start.isoformat()
                or record["end"]!=end.isoformat() or not end+16*MIN<=parse_timestamp(record["checked"])<=utc_now()
                or any(s.get("plan")!=snap["report"]["plan_hash"] for s in record["samples"] if "error" not in s)):
            raise ValueError("Inconsistent batch")
        rows.extend(pair(record["samples"],record["quotes"],snap["plan"]))
        start = end
    return dict(through=start.isoformat(),**summary(rows))


if __name__=="__main__":
    market = clients()[1]
    while utc_now()<CLOSE+60*MIN:
        try:
            snap = read_trial_snapshot(Database(Settings.from_env().database_path),"momentum-forward-paper-v1")
            result = report(Path.cwd(),snap,utc_now(),market)
            print(utc_now(),result,flush=True)
            if result["through"]==CLOSE.isoformat():
                break
        except Exception as exc:
            print(type(exc).__name__,flush=True)
        sleep(120)
