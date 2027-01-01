"""Pre-entry controls for the Dec 29 named purchase pair, without orders."""
from pathlib import Path
from time import sleep

from analysis import named_controls as c
from analysis import named_purchases as p

n = c.n
PIN = "db646ae502f38cd3a3ab77b1ff3255da36ebeaf93f9869eb3322cb65744e1819"


def compare(row):
    a,b,q = (row[k] for k in ("primary","alternate","tech"))
    if None in (a,b,q):
        return dict(status="unpaired")
    gaps = {"GOOGL vs SPY":a,"GOOG vs SPY":b,"GOOGL vs QQQ":a-q,"GOOG vs QQQ":b-q}
    return dict(status="measured",gaps=gaps,positive=min(gaps.values())>0)


def merge(primary, extra):
    if not primary.get("SPY") or primary["SPY"]!=extra.get("SPY"):
        return None
    return {**primary,"GOOG":extra.get("GOOG"),"QQQ":extra.get("QQQ")}


def report(root,market=None):
    base = root/p.ROOT
    plan = n.load(base/"sensitivity-plan.json")
    if (n.digest(plan)!=PIN or plan["primary"]!=p.PIN or plan["history"]!=c.PLAN
            or plan["entry"]!=p.ENTRY.isoformat() or plan["exit"]!=p.END.isoformat()
            or max(n.parse_timestamp(plan[k]) for k in ("recorded","broker"))>=p.ENTRY):
        raise ValueError("Invalid control plan")
    official = p.report(root)
    raw = {}
    for key,at in (("first",p.ENTRY),("last",p.END)):
        path = base/("control-"+key+".json")
        due = at+16*n.MIN
        if n.utc_now()<due or (not path.exists() and market is None):
            return dict(status="pending")
        if not path.exists():
            quotes = n.latest(market,at,plan["controls"])
            n.publish(path,dict(pin=PIN,key=key,checked=n.utc_now().isoformat(),quotes=quotes))
        saved = n.load(path)
        if (saved["pin"]!=PIN or saved["key"]!=key
                or not due<=n.parse_timestamp(saved["checked"])<=n.utc_now()):
            raise ValueError("Control quote mismatch")
        raw[key] = saved["quotes"]
    if official["status"]!="measured":
        return dict(status=official["status"])
    for key in raw:
        raw[key] = merge(n.load(base/(key+".json"))["quotes"],raw[key])
        if raw[key] is None:
            return dict(status="SPY mismatch")
    def gap(symbols):
        row = n.replay(symbols,p.ENTRY,p.END,raw)
        return row["gap_pp"] if row["entered"]==len(symbols) else None
    primary = gap(["GOOGL","AAPL"])
    if primary!=official["gap_pp"]:
        raise ValueError("Original comparison changed")
    return compare(dict(primary=primary,alternate=gap(["GOOG","AAPL"]),tech=gap(["QQQ"])))


if __name__=="__main__":
    market = n.clients()[1]
    while n.utc_now()<p.END+1440*n.MIN:
        try:
            result = report(Path.cwd(),market)
            print(n.utc_now(),result,flush=True)
            if result["status"]!="pending":
                break
        except Exception as exc:
            print(n.utc_now(),type(exc).__name__,flush=True)
        sleep(60)
