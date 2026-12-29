"""Forward-only Frontier ownership hypothesis. No order path."""
from datetime import timedelta
from pathlib import Path
from time import sleep

from analysis.ownership_13g import BASE, load, publish, parse_timestamp, utc_now
from analysis.purchase_quotes import latest, normalize, point_reason, clients
from finance_ai.strategy_experiment import digest

PIN = "e124f060c425d82bec4b3f7c082ff8830b0d388e99636626e02877f7947248de"
SYMBOLS = ("ULCC","SPY","JETS")
DELAY = timedelta(minutes=16)


def point(raw, when):
    pair = {s:normalize(raw.get(s)) for s in SYMBOLS}
    return pair, {s:point_reason(pair,s,when) for s in SYMBOLS}


def evaluate(raw, start, end):
    checks = {}
    points = []
    for key,when in (("entry",start),("exit",end)):
        pair, checks[key] = point(raw[key],when)
        points.append(pair)
    first,last = points
    def passed(s):
        return all(c[s]=="pass" for c in checks.values())
    if not passed("ULCC"):
        return dict(status="unscored",checks=checks)
    def growth(s):
        return (last[s]["ask"]+last[s]["bid"])/(first[s]["ask"]+first[s]["bid"])
    gap = 100*(growth("ULCC")-growth("SPY"))
    net = 100*(last["ULCC"]["bid"]/first["ULCC"]["ask"]*.999/1.001-growth("SPY"))
    sector = None
    if passed("JETS") and all(abs((parse_timestamp(p["JETS"]["time"])-
            parse_timestamp(p["ULCC"]["time"])).total_seconds())<=5 for p in points):
        sector = 100*(growth("ULCC")-growth("JETS"))
    return dict(status="measured",checks=checks,gap=gap,net=net,sector=sector)


def report(root, market=None):
    folder = root/BASE
    call = load(folder/"ulcc-call.json")
    filing = load(folder/"000119312526511556.json")
    start,end = map(parse_timestamp,(call["entry"],call["end"]))
    now = utc_now()
    recorded = parse_timestamp(call["checked"])
    if (digest(call)!=PIN or digest(filing)!=call["filing"] or not
            parse_timestamp(filing["checked"])<=recorded<start<end or recorded>now):
        raise ValueError("Changed registration")
    raw = {}
    for key,when in (("entry",start),("exit",end)):
        due = when+DELAY
        path = folder/("ulcc-"+key+".json")
        if now<due or (market is None and not path.exists()):
            return dict(status="pending" if now<due else "awaiting quotes",due=due.isoformat(),
                        entry_checks=point(raw["entry"],start)[1] if "entry" in raw else None)
        if not path.exists():
            quotes = latest(market,when,["ULCC","JETS"])
            publish(path,dict(pin=PIN,key=key,checked=utc_now().isoformat(),quotes=quotes))
            now = utc_now()
        saved = load(path)
        if saved["pin"]!=PIN or saved["key"]!=key or not due<=parse_timestamp(saved["checked"])<=now:
            raise ValueError("Invalid quote evidence")
        raw[key] = saved["quotes"]
    return evaluate(raw,start,end)


if __name__=="__main__":
    market = clients()[1]
    while utc_now()<parse_timestamp("2026-12-30T21:00Z"):
        try:
            row = report(Path.cwd(),market)
            print(utc_now(),row,flush=True)
            if row["status"]!="pending":
                break
            sleep(max(1,min(900,(parse_timestamp(row["due"])-utc_now()).total_seconds())))
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
            sleep(180)
