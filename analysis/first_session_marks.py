"""Reprice first-session dashboard marks at paired delayed consolidated quotes."""
from pathlib import Path
from datetime import timedelta
from finance_ai.trial_ledger import calculate_books
from math import isfinite
from analysis.forecast_watch import publish
from analysis.opening_execution import clients, Settings, Database, read_trial_snapshot
from finance_ai.afternoon_breadth import load
from finance_ai.inventory_quotes import boundary, MissingQuote
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now, parse_timestamp
from finance_ai.trial_qqq import DELAY, midpoint


def bounds(books, quotes, at, plan):
    values, times = [], []
    for leg in ("strategy", "control"):
        book = books[leg]
        (symbol, qty), = book["positions"].items()
        q = quotes[symbol]
        cash = book["cash"]
        if not isfinite(qty) or qty <= 0 or not isfinite(cash):
            raise ValueError("Invalid holdings")
        mid = midpoint(q, at, plan)
        times.append(parse_timestamp(q["time"]))
        values.append([cash + qty*p for p in (q["bid"], mid, q["ask"])])
    if abs((times[0]-times[1]).total_seconds()) > plan["max_mark_skew_seconds"]:
        raise ValueError("Unpaired quotes")
    return [100*(x-y)/plan["initial_cash_each_leg"] for x,y in zip(values[0], reversed(values[1]))]


def review(root, snap, now, market=None):
    r, plan = snap["report"], snap["plan"]
    orders = [o for o in snap["orders"] if o["filled_qty"] > 0 and o["execution_session"] == r["first_session"]]
    if (len(orders)!=2 or {o["leg"] for o in orders}!={"strategy","control"}
            or any(o["side"]!="buy" or o["status"]!="filled" for o in orders)):
        return []
    symbols = sorted({o["symbol"] for o in orders})
    if len(symbols)!=2:
        return []
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],max_skew_seconds=plan["max_mark_skew_seconds"])
    if not snap["comparison_marks"]:
        return []
    books = calculate_books(plan,orders)
    end = parse_timestamp(snap["comparison_marks"][0]["observed_at"]) + timedelta(minutes=20)
    rows = []
    for m in snap["comparison_marks"]:
        at = parse_timestamp(m["observed_at"])
        if m["execution_session"]!=r["first_session"] or at+DELAY>now or at>end:
            continue
        if any(parse_timestamp(o["filled_at"])>at for o in orders):
            raise ValueError("Mark before purchase")
        key = digest(["sip", symbols, at.isoformat(), limits])
        path = root/"research_runs/first-session-marks"/(key+".json")
        gap = 100*(m["strategy_equity"]-m["control_equity"])/plan["initial_cash_each_leg"]
        row = {"Time UTC":at.strftime("%H:%M:%S"), "Dashboard":gap, "Status":"Pending"}
        rows.append(row)
        if not path.exists() and market is not None:
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            try:
                data = boundary(market,at,limits,symbols)
            except MissingQuote:
                row["Status"] = "No pair"
                continue
            publish(path,dict(key=key,checked=now.isoformat(),quotes=data))
        if not path.exists():
            continue
        saved = load(path)
        if saved["key"]!=key or not at+DELAY<=parse_timestamp(saved["checked"])<=now:
            raise ValueError("Invalid capture")
        low,mid,high = bounds(books,saved["quotes"],at,plan)
        row.update(Low=low,Mid=mid,High=high,Status="Ahead" if low>0 else "Behind" if high<0 else "Overlaps")
    return rows


if __name__=="__main__":
    db = Database(Settings.from_env().database_path)
    snap = read_trial_snapshot(db,"momentum-forward-paper-v1")
    for row in review(Path.cwd(),snap,utc_now(),clients()[1]):
        print(row)
