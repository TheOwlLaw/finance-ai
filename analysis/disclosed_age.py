"""Distinguish headline age from transaction age and compare matched windows."""
from analysis import disclosed_before as before, disclosed_interim as interim
from analysis.disclosed_outcome import ENTRY, NAMES, BASE, parse_timestamp, load
from analysis.purchase_window import stamp


def elapsed(published,seen,calendar):
    if seen<published:
        raise ValueError("Receipt before publication")
    seconds = 0.
    previous = None
    for day in calendar:
        start,end = stamp(day,"open"),stamp(day,"close")
        if end<=start or (previous and previous>=start):
            raise ValueError("Invalid trading calendar")
        seconds += max(0,(min(end,seen)-max(start,published)).total_seconds())
        previous = end
    return seconds/60


def audit(root):
    old = {r["Ticker"]:r for r in before.report(root)}
    current = {r["Ticker"]:r for r in interim.report(root)["rows"]}
    calendar = load(root/before.OUT)["calendar"]
    hits = load(root/BASE/"20261229T07Z.json")["hits"]
    rows = []
    for hit in hits:
        s = before.q.match(hit["title"])["symbol"]
        if s not in NAMES:
            continue
        seen,pub = map(parse_timestamp,(hit["seen"],hit["published"]))
        if seen>=ENTRY or seen.date()!=ENTRY.date():
            raise ValueError("Unexpected receipt")
        item = current[s]
        late = None if item["Reference"]=="Cash" else len(NAMES)*item["Contribution vs SPY (pp)"]
        rows.append({"Ticker":s,"Hours to receipt":(seen-pub).total_seconds()/3600,
                     "Trading minutes before receipt":elapsed(pub,seen,calendar),
                     "Earlier start ET":old[s]["Start ET"],
                     "Earlier vs SPY (pp)":old[s]["vs SPY (pp)"],"Interim vs SPY (pp)":late})
    if sorted(r["Ticker"] for r in rows)!=NAMES:
        raise ValueError("Unexpected tickers")
    return rows
