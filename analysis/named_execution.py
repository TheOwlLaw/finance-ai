"""Read-only execution diagnostics for the fixed named-purchase comparison."""
from analysis import named_sensitivity as sensitivity
from analysis.purchase_quotes import normalize, point_reason
from finance_ai.form4_liquidity import inspect

p = sensitivity.p
n = p.n


def audit(raw,at,symbols,entry):
    quotes = {s:normalize(raw.get(s)) for s in [*symbols,"SPY"]}
    rows = []
    for symbol,q in quotes.items():
        reason = point_reason(quotes,symbol,at)
        row = {"Symbol":symbol,"Check":reason}
        if "error" not in q:
            spread,_ = inspect(q,quotes["SPY"])
            row.update({"Age (s)":round((at-n.parse_timestamp(q["time"])).total_seconds(),4),
                        "Spread (bps)":round(spread,3),"Bid":q["bid"],"Ask":q["ask"]})
            if entry and symbol!="SPY" and reason=="pass":
                row["Break-even bid ($)"] = round(q["ask"]*1.001/.999,4)
        rows.append(row)
    return rows


def report(root):
    # Both readers verify the plans, quote archive hashes and acquisition times.
    primary = p.report(root)
    secondary = sensitivity.report(root)
    base = root/p.ROOT
    now = n.utc_now()
    stages = []
    for key,at in (("first",p.ENTRY),("last",p.END)):
        path = base/(key+".json")
        if now<at+16*n.MIN or not path.exists():
            break
        record = n.load(path)
        if record["pin"]!=p.PIN or record["key"]!=key or not at+16*n.MIN<=n.parse_timestamp(record["checked"])<=now:
            raise ValueError("Invalid primary receipt")
        raw = record["quotes"]
        names = ["AAPL","GOOGL"]
        control = base/("control-"+key+".json")
        status = "awaiting controls"
        if control.exists():
            other = n.load(control)
            if other["pin"]!=sensitivity.PIN or other["key"]!=key or not at+16*n.MIN<=n.parse_timestamp(other["checked"])<=now:
                raise ValueError("Invalid control receipt")
            matched = sensitivity.merge(raw,other["quotes"])
            if matched is not None:
                raw = matched
                names.extend(["GOOG","QQQ"])
                status = "identical SPY quote"
            else:
                status = "SPY mismatch"
        rows = audit(raw,at,names,key=="first")
        stages.append(dict(label="Entry" if key=="first" else "Exit",control=status,rows=rows))
    return dict(stages=stages,primary=primary["status"],controls=secondary["status"])
