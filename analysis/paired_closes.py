"""Independent price references during the December monitoring gap."""
from analysis.trial_first_close import (ROOT, calculate_books, reference, load,
                                        parse_timestamp, utc_now)
from analysis.purchase_quotes import normalize, point_reason


def compare(books, budget, raw, at):
    quotes = {s:normalize(raw.get(s)) for s in ("DBC","SPY")}
    if point_reason(quotes,"DBC",at)!="pass":
        raise ValueError("Unpaired reference")
    def move(leg,s):
        book = books[leg]
        if set(book["positions"])!={s} or book["positions"][s]<=0:
            raise ValueError("Unexpected holdings")
        price = (quotes[s]["bid"]+quotes[s]["ask"])/2
        return 100*((book["cash"]+book["positions"][s]*price)/budget-1)
    a,b = move("strategy","DBC"),move("control","SPY")
    return {"Session":at.date().isoformat(),"DBC (%)":round(a,3),
            "SPY (%)":round(b,3),"Gap (pp)":round(a-b,3)}


def report(root,snapshot):
    now = utc_now()
    if snapshot["report"]["first_session"]!="2026-12-29":
        return []
    if reference(root,snapshot,now)["status"]!="measured":
        return []
    rows = []
    for d in ("30","31"):
        day = "2026-12-"+d
        path = root/ROOT/("dec"+d+"-offline-check.json")
        at = parse_timestamp(day+"T20:59:55Z")
        if not path.exists() or now<=at:
            continue
        orders = [o for o in snapshot["orders"] if o["execution_session"]<=day]
        if len(orders)!=2 or any(o["status"]!="filled" or o["side"]!="buy"
                or o["execution_session"]!="2026-12-29" for o in orders):
            break
        plan = snapshot["plan"]
        rows.append(compare(calculate_books(plan,orders),plan["initial_cash_each_leg"],
                            load(path)["q"],at))
    return rows
