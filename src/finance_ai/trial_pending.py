"""Read-only explanation of incomplete paper decisions."""


def pending_decision(snapshot):
    decision = snapshot.get("decision")
    if (not decision or snapshot["report"]["status"] != "armed"
            or decision["status"] not in ("planned", "missed_window")):
        return None
    date = decision["execution_session"]
    rows = []
    for leg, target in (("strategy", decision["target"]), ("control", snapshot["plan"]["benchmark"])):
        positions = snapshot["report"]["books"][leg]["positions"]
        orders = [o for o in snapshot["orders"] if o["leg"] == leg and o["execution_session"] == date]
        detail = "No order recorded this session"
        if orders:
            last = orders[-1]
            status = last["status"]
            detail = {
                "local_expired": "Expired locally before submission",
                "planned": "Planned locally",
                "unknown": "Awaiting broker confirmation",
                "submitting": "Submission awaiting confirmation",
            }.get(status, status.replace("_", " ").capitalize())
            detail = f"{last['side'].title()} {last['symbol']} · {detail}"
        rows.append({"Allocation": leg.title(), "Target": target or "Cash",
                     "Recorded holdings": ", ".join(f"{s} {q:.9g}" for s,q in positions.items() if q>0) or "Cash",
                     "Latest order": detail})
    message = ("Entry window missed" if decision["status"]=="missed_window" else "Decision pending")
    if decision["target"] and sum(r["Recorded holdings"]!="Cash" for r in rows)==1:
        message += ". Only one allocation has recorded exposure. Price moves can skew the comparison"
    return f"{date} · {message}.", rows


def shared_exposure(snapshot):
    """Compare fixed positions from the first shared valuation, excluding flat cash."""
    from math import isfinite
    from .timeutils import parse_timestamp
    report = snapshot["report"]
    if report["comparison_status"] != "measured":
        return None
    marks = snapshot["comparison_marks"]
    first,last = marks[0],marks[-1]
    start = parse_timestamp(first["observed_at"])
    if parse_timestamp(last["observed_at"]) <= start:
        return None
    orders = [o for o in snapshot["orders"] if o["filled_qty"]>0]
    if any(o["side"]!="buy" or not o["filled_at"] or parse_timestamp(o["filled_at"])>start
           or o["status"] not in ("filled","canceled","expired") for o in orders):
        return None
    positions = []
    for leg in ("strategy","control"):
        book = report["books"][leg]
        buys = [o for o in orders if o["leg"]==leg]
        if len(buys)!=1 or set(book["positions"])!={buys[0]["symbol"]}:
            return None
        cash = book["cash"]
        initial = first[leg+"_equity"]-cash
        final = last[leg+"_equity"]-cash
        if not all(isfinite(v) and v>0 for v in (initial,final)):
            return None
        positions.append((initial,final/initial-1,buys[0]["status"]!="filled"))
    budget = snapshot["plan"]["initial_cash_each_leg"]
    if not isfinite(budget) or budget<=0:
        return None
    (a,x,p),(b,y,q) = positions
    actual = 100*(a*x-b*y)/budget
    equal = 100*min(a,b)*(x-y)/budget
    return dict(strategy=a,control=b,partial=p or q,actual=actual,equal=equal,
                size_effect=actual-equal,reversal=actual*equal<0 and min(abs(actual),abs(equal))>1e-9)


def partial_buy_warnings(snapshot):
    """Flag the latest positive buy for each held position, even before valuation."""
    for leg, book in snapshot["report"].get("books", {}).items():
        for symbol, quantity in book["positions"].items():
            if quantity <= 0:
                continue
            buy = next((o for o in reversed(snapshot["orders"])
                        if o["leg"] == leg and o["symbol"] == symbol
                        and o["side"] == "buy" and o["filled_qty"] > 0), None)
            if buy and buy["status"] in ("canceled", "expired"):
                yield (f"{leg.title()} buy {buy['status']} after a partial fill of "
                       f"{buy['filled_qty']:.9g} {symbol} shares. "
                       f"Cash remaining is USD {book['cash']:,.2f}. "
                       "Unequal exposure can affect the return comparison.")
