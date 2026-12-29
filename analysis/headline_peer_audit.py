"""Separate replay of December 29 NVDA mentions against chip peers."""
from statistics import mean
from analysis.headline_outcome import FILE, select, closing, sqlite3, score, MIN, clients, Path, parse_timestamp, utc_now, load
from analysis.forecast_watch import publish
from analysis.delayed_news_baseline import NAMES

OUT = FILE.with_name("nvda-peer-audit.json")


def measure(raw,start):
    rows = {}
    for symbol in NAMES:
        if len(raw[symbol])!=37 or len(raw["SPY"])!=37:
            return None
        rows[symbol] = score(raw,symbol,start)
    first,after = rows["NVDA"]
    peers = [pair for name,pair in rows.items() if name!="NVDA"]
    return {"First 5m vs SPY (pp)":round(first,4),"Next 30m vs SPY (pp)":round(after,4),
            "First 5m vs peers (pp)":round(first-mean(x for x,y in peers),4),
            "Next 30m vs peers (pp)":round(after-mean(y for x,y in peers),4)}


def audit(root,market=None):
    with closing(sqlite3.connect((root/FILE).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        items = [r for r in select(db) if r["symbol"]=="NVDA"]
    if {r["group"] for r in items}!={"direct","outside"} or len(items)!=2:
        raise ValueError("Missing pair")
    due = max(parse_timestamp(r["start"]) for r in items)+53*MIN
    path = root/OUT
    if not path.exists() and market is not None:
        if market.feed!="sip" or utc_now()<due:
            raise ValueError("Not ready")
        bars = {r["article"]:market.adjusted_minutes_batch(NAMES+["SPY"],r["start"],
                (parse_timestamp(r["start"])+36*MIN).isoformat()) for r in items}
        publish(path,dict(items=items,bars=bars,checked=utc_now().isoformat()))
    saved = load(path)
    if saved["items"]!=items or not due<=parse_timestamp(saved["checked"])<=utc_now():
        raise ValueError("Changed receipts")
    result = []
    for r in items:
        t = parse_timestamp(r["start"])
        metrics = measure(saved["bars"][r["article"]],t)
        result.append({"Tags":r["group"],"Start UTC":t.strftime("%H:%M"),
                       **(metrics or {"Status":"Incomplete prices"})})
    return result


if __name__=="__main__":
    print(audit(Path.cwd(),clients()[1]))
