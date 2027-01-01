"""Sector midpoint attribution for the frozen December 29 headline prediction."""
from pathlib import Path
from statistics import mean
from time import sleep
from analysis import disclosed_outcome as q
from analysis.late_purchase_sectors import assign
from analysis.purchase_quotes import normalize, point_reason

HISTORY = "7ba6d7fb0e89adc78a51c96fe0d4d2cb2a95feadbe3e8ec4c72bb0c0def0cc82"
OPEN = q.parse_timestamp("2026-12-29T14:30Z")
LOCK = q.OUT.with_name("peers.json")
PRICES = q.OUT.with_name("funds.json")


def peers(root):
    path = root/LOCK
    saved = q.load(path)
    if q.digest(saved)!=HISTORY:
        raise ValueError("Changed historical snapshot")
    picks = assign("2026-12-29",q.NAMES,saved["history"])
    checked = q.parse_timestamp(saved["checked"])
    if saved["pin"]!=q.PIN or picks!=saved["picks"] or checked>=OPEN or checked>q.utc_now():
        raise ValueError("Changed peers")
    return picks


def attribute(picks,stocks,funds):
    rejected = stocks["result"]["rejected"]
    def mid(label,s,t):
        pair = {"SPY":normalize(stocks["raw"][label]["SPY"])}
        if s!="SPY":
            pair[s] = normalize(funds[label].get(s))
        if point_reason(pair,s,t)!="pass":
            raise ValueError("Invalid comparison quote")
        return (pair[s]["bid"]+pair[s]["ask"])/2
    def growth(s):
        return mid("last",s,q.END)/mid("first",s,q.ENTRY)
    spy = growth("SPY")
    control = mean(1. if s in rejected else growth(f or "SPY") for s,f in picks.items())
    gap = 100*(control-spy)
    return dict(peer_pp=gap,residual_pp=stocks["result"]["gap_pp"]-gap)


def report(root,write=False):
    result = q.report(root,write)
    picks = peers(root)
    if result["status"]!="measured":
        return dict(status=result["status"],picks=picks)
    stocks = q.load(root/q.OUT)
    key = q.digest([stocks,picks])
    path = root/PRICES
    if not path.exists():
        if not write:
            return dict(status="awaiting fund prices",picks=picks)
        broker,market = q.clients()
        checked = q.checked_time(broker)
        if checked<q.DUE:
            raise ValueError("Too early")
        names = sorted(set(picks.values())-{None})
        raw = dict(first=q.latest(market,q.ENTRY,names),last=q.latest(market,q.END,names))
        q.publish(path,dict(key=key,checked=checked.isoformat(),raw=raw))
    saved = q.load(path)
    if saved["key"]!=key or not q.DUE<=q.parse_timestamp(saved["checked"])<=q.utc_now():
        raise ValueError("Changed comparison")
    return dict(status="measured",picks=picks,**attribute(picks,stocks,saved["raw"]))


if __name__=="__main__":
    while q.utc_now()<q.parse_timestamp("2027-01-05T21:16Z"):
        try:
            row = report(Path.cwd(),True)
            print(q.utc_now(),row,flush=True)
            if row["status"]!="pending":
                break
        except Exception as exc:
            print(q.utc_now(),type(exc).__name__,flush=True)
        sleep(max(60,min(1800,(q.DUE-q.utc_now()).total_seconds())))
