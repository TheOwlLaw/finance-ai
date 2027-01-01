"""Prospective adverse-news test. One observation per issuer and trading session."""
from collections import defaultdict
from math import isfinite
from statistics import mean
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp

PRIORITY = ("SEC","FTC","White House")
START = parse_timestamp("2026-12-29T14:35Z")


def combine(feeds):
    grouped = defaultdict(list)
    for rank,source in enumerate(PRIORITY):
        for row in feeds[source]:
            if source=="White House" and row.get("Sample")!="Forward":
                continue
            at = parse_timestamp(row["Entry"])
            if at<START:
                continue
            grouped[at.astimezone(NY).date(),row["Stock"]].append((at,rank,row))
    rows = []
    daily = defaultdict(list)
    for (day,symbol),observations in sorted(grouped.items()):
        observations.sort(key=lambda o:o[:2])
        at,rank,first = observations[0]
        result = dict(Session=str(day),Stock=symbol,Source=PRIORITY[rank],
                      Entry=at.astimezone(NY).strftime("%H:%M:%S"),Peer=first["Peer"],
                      Reports=len(observations),Status=first["Status"])
        if first["Status"]=="Measured":
            spy,peer = first["vs SPY (pp)"],first["vs peer (pp)"]
            if not all(map(isfinite,(spy,peer))):
                raise ValueError("Nonfinite relative return")
            hit = spy < -1e-9 and peer < -1e-9
            result.update({"vs SPY (pp)":spy,"vs peer (pp)":peer,"Behind both":hit})
            daily[day].append((spy,peer,hit))
        rows.append(result)
    if not daily:
        return rows,None
    values = [mean(mean(row[i] for row in group) for group in daily.values()) for i in range(3)]
    return rows,dict(days=len(daily),measured=sum(map(len,daily.values())),
                     spy=values[0],peer=values[1],hit=100*values[2])
