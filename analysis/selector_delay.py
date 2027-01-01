"""Prospective test of selector timing using the original archived decisions."""
from pathlib import Path
from analysis.selector_forward import (CAL, PLAN, ROOT, check, digest, due, inputs,
    load, parse_timestamp, read_bars, simulate)

PIN = "1cca8ef18acd0d3eb4e6152b708f2cffaac46792402f7f82082e42f36bca652c"


def targets(rows):
    recommendations = []
    for previous,current in zip(rows,rows[1:]):
        if "rule" not in previous or "rule" not in current:
            break
        prior = previous["rule"]
        if prior not in ("SPY","QQQ","Momentum"):
            raise ValueError("Unexpected rule")
        delayed = current["momentum"] if prior=="Momentum" else prior
        recommendations.append(dict(start=current["start"],end=current["end"],
                                    current=current["target"],delayed=delayed))
    return recommendations


def compare(days,bars,choices,fees):
    if (not choices or len(days)!=21*len(choices) or days!=sorted(set(days)) or
            any(c["start"]!=days[i*21] or c["end"]!=days[i*21+20] for i,c in enumerate(choices))):
        raise ValueError("Missing or discontinuous trial")
    results = []
    for fee in fees:
        values = {}
        for name in ("current","delayed","SPY","QQQ"):
            schedule = {c["start"]:(c.get(name,name),False) for c in choices}
            values[name] = 100*simulate(days,bars,schedule,fee)["base"]["net"]
        results.append(dict(bps=fee,**values))
    return results


def verdict(choices,scores):
    if len(choices)!=2 or [s["bps"] for s in scores]!=[10,30]:
        return "Pending"
    if all(c["current"]==c["delayed"] for c in choices):
        return "Inconclusive | identical holdings"
    return "Passed" if all(s["current"]>max(s["SPY"],s["delayed"])+1e-9 for s in scores) else "Did not pass"


def report(root,now):
    reg = load(Path(__file__).with_name("selector_delay_plan.json"))
    dates,strategy = inputs(root)
    first = load(root/ROOT/(dates[399]+".json"))
    if (digest(reg)!=PIN or reg["calendar"]!=CAL or reg["plan"]!=PLAN or
            reg["first"]!=digest(first) or reg["starts"]!=dates[399:462:21] or reg["end"]!=dates[461]
            or not parse_timestamp(reg["registered"])<=now
            or parse_timestamp(reg["registered"])>=due(dates[420]).replace(hour=9,minute=30)):
        raise ValueError("Invalid timing registration")
    rows = check(root,now)
    if any(r["status"]=="missed" for r in rows):
        return "Missed decision",[],[]
    choices = targets(rows)
    count = 0
    for row in rows[1:]:
        if row["status"]!="scored":
            break
        count += 1
    scores = []
    if count:
        saved = load(root/ROOT/(rows[count]["start"]+".result.json"))
        span = dates[399:420+21*count]
        bars = read_bars(saved["raw"],span,strategy)
        scores = compare(span[21:],bars,choices[:count],reg["fees"])
    status = verdict(choices[:count],scores)
    if any(r["status"]=="awaiting prices" for r in rows[1:]):
        status = "Awaiting prices"
    return status,choices,scores
