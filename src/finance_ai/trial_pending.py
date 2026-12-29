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
