"""Single prospective quote test of the initial additional purchase snapshot."""
from pathlib import Path
from time import sleep
from analysis.disclosed_purchases import BASE, match
from analysis.late_purchase_quotes import (checked_time, clients, digest, latest, load,
    parse_timestamp, publish, replay, utc_now)

PIN = "b844877bd0290f0cd91c91ecc7af202e60e6111c1ac93069c28782d592e3070b"
NAMES = "BMY CMS EMR FPS JPM KEY META NTRA ROIV SNPS TWLO XEL".split()
ENTRY = parse_timestamp("2026-12-29T14:37Z")
END = parse_timestamp("2026-12-29T20:59:55Z")
DUE = parse_timestamp("2026-12-29T21:16Z")
OUT = Path("research_runs/disclosed-outcome-v1/quotes.json")


def verify(root):
    snapshot = load(root/BASE/"20261229T07Z.json")
    if digest(snapshot)!=PIN:
        raise ValueError("Changed initial snapshot")
    symbols = {match(r["title"])["symbol"] for r in snapshot["hits"]}
    if symbols != set(NAMES)|{"SEIC","SPCX"}:
        raise ValueError("Changed coverage")


def report(root,write=False):
    verify(root)
    if utc_now()<DUE:
        return dict(status="pending")
    path = root/OUT
    if not path.exists():
        if not write:
            return dict(status="awaiting quotes")
        broker,market = clients()
        checked = checked_time(broker)
        if checked<DUE:
            raise ValueError("Too early")
        raw = dict(first=latest(market,ENTRY,NAMES),last=latest(market,END,NAMES))
        publish(path,dict(pin=PIN,names=NAMES,checked=checked.isoformat(),raw=raw,
                          result=replay(NAMES,ENTRY,END,raw)))
    saved = load(path)
    if (saved["pin"]!=PIN or saved["names"]!=NAMES or
            not DUE<=parse_timestamp(saved["checked"])<=utc_now()):
        raise ValueError("Unexpected evidence")
    result = replay(NAMES,ENTRY,END,saved["raw"])
    if result!=saved["result"]:
        raise ValueError("Quote replay mismatch")
    valid = result["entered"] and result["gap_pp"] is not None
    return dict(status="measured" if valid else "unmeasured",
                entered=result["entered"],gap_pp=result["gap_pp"] if valid else None)


if __name__=="__main__":
    while utc_now()<parse_timestamp("2027-01-05T21:16Z"):
        try:
            row = report(Path.cwd(),True)
            print(utc_now(),row,flush=True)
            if row["status"]!="pending":
                break
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(max(60,min(1800,(DUE-utc_now()).total_seconds())))
