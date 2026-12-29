"""Reprice first-day gaps at their start, midpoint and end. Historical only."""
from pathlib import Path
from analysis.first_session_marks import (bounds, boundary, MissingQuote, calculate_books,
    clients, Database, Settings, read_trial_snapshot, digest, publish, load, parse_timestamp, utc_now)
from analysis.dbc_gap_review import DAY, MIN

ROOT = Path("research_runs/dbc-paired-gaps")
TRIAL = "momentum-forward-paper-v1"


def spans(marks):
    rows = [m for m in marks if m["execution_session"]==DAY]
    for first,last in zip(rows,rows[1:]):
        a,b = [parse_timestamp(m["observed_at"]) for m in (first,last)]
        if b<=a:
            raise ValueError("Non-increasing marks")
        if b-a>=5*MIN:
            yield first,last,(a,a+(b-a)/2,b)


def snapshot(root,at,limits,now,market):
    key = digest([at.isoformat(),limits,["DBC","SPY"]])
    path = root/ROOT/(key+".json")
    if not path.exists() and market is not None:
        if market.feed!="sip" or now<at+16*MIN:
            raise ValueError("Expected delayed SIP")
        try:
            quotes = boundary(market,at,limits,["DBC","SPY"])
        except MissingQuote:
            quotes = None
        publish(path,dict(key=key,checked=now.isoformat(),quotes=quotes))
    if not path.exists():
        return "pending"
    saved = load(path)
    if saved["key"]!=key or not at+16*MIN<=parse_timestamp(saved["checked"])<=now:
        raise ValueError("Invalid capture")
    return saved["quotes"]


def report(root,snap,now,market=None):
    plan = snap["plan"]
    orders = [o for o in snap["orders"] if o["execution_session"]==DAY]
    if (len(orders)!=2 or {o["leg"]:o["symbol"] for o in orders}!={"strategy":"DBC","control":"SPY"}
            or any(o["side"]!="buy" or o["status"]!="filled" for o in orders)):
        raise ValueError("Unexpected holdings")
    books = calculate_books(plan,orders)
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    rows = []
    for first,last,times in spans(snap["comparison_marks"]):
        if times[-1]+16*MIN>now:
            continue
        if any(parse_timestamp(o["filled_at"])>times[0] for o in orders):
            raise ValueError("Before entry")
        quotes = [snapshot(root,t,limits,now,market) for t in times]
        rows.append(explain(first,last,times,quotes,books,plan))
    return rows


def explain(first,last,times,quotes,books,plan):
    def gap(m):
        return 100*(m["strategy_equity"]-m["control_equity"])/plan["initial_cash_each_leg"]
    row = {"Start UTC":times[0].strftime("%H:%M:%S"),"Minutes":round((times[-1]-times[0]).total_seconds()/60,2),
           "Last shown":gap(first),"Next shown":gap(last)}
    if "pending" in quotes:
        return dict(row,Status="Pending")
    if None in quotes:
        return dict(row,Status="No pair")
    start,mid,end = [bounds(books,q,t,plan) for q,t in zip(quotes,times,strict=True)]
    row.update({"Midpoint low":mid[0],"Midpoint":mid[1],"Midpoint high":mid[2],
                "Feed difference at start":start[1]-gap(first),
                "Move to midpoint":mid[1]-start[1],
                "Change from last shown":mid[1]-gap(first),
                "Feed difference at end":end[1]-gap(last)})
    return dict(row,Status="Behind" if mid[2]<0 else "Ahead" if mid[0]>0 else "Overlaps")


if __name__=="__main__":
    snap = read_trial_snapshot(Database(Settings.from_env().database_path),TRIAL)
    for row in report(Path.cwd(),snap,utc_now(),clients()[1]):
        print({k:round(v,4) if isinstance(v,float) else v for k,v in row.items()})
