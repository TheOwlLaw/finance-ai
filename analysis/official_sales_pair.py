"""Compare two long-only headline baskets attributed to the same official."""
from time import sleep
from analysis import disclosed_outcome as buys, official_sales as sales
from analysis.disclosed_outcome import ENTRY, END, DUE
from analysis.late_purchase_quotes import (Path, checked_time, clients, digest, latest,
    load, parse_timestamp, publish, replay, utc_now)

PIN = "7b9777aff90df0f9e821c56804dab3f5c86198248f5b4525cdca11c5524e7135"
LABEL = "Rep. Lucy McBath"


def groups(bought,sold):
    return dict(purchases=sorted(bought-sold),sales=sorted(sold-bought),
                excluded=sorted(bought & sold))


def plan(root):
    buys.verify(root)
    snapshot = load(root/sales.SOURCE)
    if digest(snapshot)!=PIN:
        raise ValueError("Sale snapshot mismatch")
    def names(rows,parser):
        result = set()
        for r in rows:
            item = parser(r["title"])
            if not parse_timestamp(r["published"])<=parse_timestamp(r["seen"])<ENTRY:
                raise ValueError("Invalid receipt")
            if item["speaker"]==LABEL:
                result.add(item["symbol"])
        return result
    bought = names(load(root/buys.BASE/"20261229T07Z.json")["hits"],buys.match)
    sold = names(snapshot["hits"],sales.match)
    return dict(baskets=groups(bought,sold),speaker=LABEL,pins=[buys.PIN,PIN],
                entry=ENTRY.isoformat(),end=END.isoformat(),rule="long-only-10bp-v1")


def score(baskets,raw):
    labels = ("purchases","sales")
    results = {k:replay(baskets[k],ENTRY,END,raw) for k in labels}
    valid = all(r["entered"] and r["gap_pp"] is not None for r in results.values())
    gap = results["purchases"]["gap_pp"]-results["sales"]["gap_pp"] if valid else None
    return dict(details=results,purchase_minus_sale_pp=gap)


def check(root, *, write=True):
    call = plan(root)
    folder = root/sales.ROOT
    path = folder/"paired.json"
    now = utc_now()
    if write and not path.exists() and now<ENTRY:
        publish(path,dict(call=call,registered=now.isoformat()))
    record = load(path)
    if record["call"]!=call or not parse_timestamp(record["registered"])<ENTRY:
        raise ValueError("Unexpected registration")
    baskets = call["baskets"]
    if now<DUE:
        return dict(status="pending",counts={k:len(v) for k,v in baskets.items()})
    out = folder/"paired-result.json"
    if not out.exists():
        if not write:
            return dict(status='awaiting quotes')
        broker,market = clients()
        at = checked_time(broker)
        if at<DUE:
            raise ValueError("Too early")
        symbols = sorted(baskets["purchases"]+baskets["sales"])
        raw = dict(first=latest(market,ENTRY,symbols),last=latest(market,END,symbols))
        publish(out,dict(pin=digest(record),checked=at.isoformat(),raw=raw,result=score(baskets,raw)))
    saved = load(out)
    if (saved["pin"]!=digest(record) or not DUE<=parse_timestamp(saved["checked"])<=utc_now()
            or saved["result"]!=score(baskets,saved["raw"])):
        raise ValueError("Invalid outcome")
    return saved["result"]


if __name__=="__main__":
    import sys
    while utc_now()<parse_timestamp("2027-01-05T21:16Z"):
        try:
            result = check(Path.cwd())
            print(utc_now(),result,flush=True)
            if result.get("status")!="pending" or "--watch" not in sys.argv:
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(max(60,min(1800,(DUE-utc_now()).total_seconds())))
