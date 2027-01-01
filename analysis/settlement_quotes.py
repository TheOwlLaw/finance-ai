"""Settlement recap study. Historical example and prospective sample stay separate."""
from pathlib import Path
from time import sleep
import sys
from analysis.praise_forward import CAL, PEER, STOP, measure, parse_timestamp, session, utc_now, Settings, digest
from finance_ai.official_deals import read_deals, settlements

START = parse_timestamp("2026-12-29T14:00Z")
HISTORY = [dict(date="2026-12-18",open="09:30",close="16:00")]
BASE = Path("research_runs/settlement-quotes-v1")


def selected(records, now, historical):
    seen = set()
    for r in sorted(records,key=lambda x:(x["observed"],x["sources"][0])):
        t,p,s = r["observed"],r["published"],r["symbol"]
        if not p <= t <= now or s not in PEER:
            continue
        if historical:
            if (s,r["agency"],r["dollars"],t.isoformat()) != (
                    "GOOGL","FTC",1000000000,"2026-12-17T21:27:45.136391+00:00"):
                continue
        elif not START <= p <= t < STOP:
            continue
        start,end = session(HISTORY if historical else CAL,t)
        key = s,end.date()
        if key in seen:
            continue
        seen.add(key)
        yield dict(symbol=s,peer=PEER[s],receipt=t.isoformat(),start=start.isoformat(),end=end.isoformat(),
                   identity=digest([r["agency"],s,r["dollars"],r["sources"][0],p.isoformat(),t.isoformat()]))


def report(root, records, now, write=False):
    rows = []
    for historical,label in ((True,"Historical"),(False,"Forward")):
        events = selected(records,now,historical)
        for row in measure(root/BASE/label,events,now,write):
            rows.append({"Sample":label,**row})
    return rows


if __name__=="__main__":
    while True:
        try:
            records = read_deals(Settings.from_env().database_path,settlements)
            print(utc_now(),report(Path.cwd(),records,utc_now(),True),flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv or utc_now()>=parse_timestamp("2027-02-04T00:00Z"):
            break
        sleep(900)
