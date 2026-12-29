"""White House defense headlines and next-session ETF performance. Research only."""
from pathlib import Path
import re
from time import sleep
from urllib.parse import urlsplit
from analysis import delayed_news as n
from finance_ai.leadership_forward import stamp

PIN = "4ecd8daba60d0aa049f7312e7ad50d5c010f2895ef461fac1b76468d2db149a1"
ROOT = Path("research_runs/defense-forward")
PLAN = n.load(Path(__file__).with_name("defense_calendar.json"))
if n.digest(PLAN)!=PIN:
    raise ValueError("Changed plan")


def select(rows,cutoff):
    found = []
    seen = set()
    for title,url,p,t in sorted(rows,key=lambda row:row[3]):
        u = urlsplit(url)
        if u.scheme!="https" or u.hostname not in ("www.whitehouse.gov","whitehouse.gov"):
            continue
        key = u.path.rstrip("/")
        if not key or key in seen:
            continue
        seen.add(key)
        pub,received = n.parse_timestamp(p),n.parse_timestamp(t)
        if (pub and received and cutoff-1440*n.MIN<received<=cutoff
                and pub<=received<=pub+15*n.MIN and re.search(PLAN["pattern"],title,re.I)):
            found.append(dict(title=title,url=url,published=p,received=t))
    return found


def read(database,cutoff):
    with n.closing(n.sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        return select(db.execute("""SELECT v.title,e.canonical_url,v.published_at,v.retrieved_at
            FROM events e JOIN event_versions v ON e.id=v.event_id
            WHERE e.provider='White House' ORDER BY v.retrieved_at,v.id"""),cutoff)


def compare(first,last,raw):
    gaps = []
    for symbol in ("ITA","XLI"):
        r = n.replay([symbol],first,last,raw)
        if not r["entered"] or r["gap_pp"] is None:
            return dict(status="unpaired")
        gaps.append(r["gap_pp"])
    return dict(status="measured",spy=gaps[0],industrials=gaps[0]-gaps[1],
                won=gaps[0]>max(0,gaps[1]))


def report(root,database,online=False):
    result = []
    unlock = 0
    market = None
    pending = []
    for i,day in enumerate(PLAN["days"]):
        opening = stamp(day,"open")
        cutoff = opening-15*n.MIN
        now = n.utc_now()
        if now<cutoff:
            break
        path = root/ROOT/(day["date"]+".json")
        row = dict(session=day["date"],sample="seed" if i==0 else "forward")
        if not path.exists() and online and now<opening:
            hits = read(database,cutoff)
            clock = n.parse_timestamp(n.clients()[0].clock()["timestamp"])
            checked = n.utc_now()
            if abs((checked-clock).total_seconds())>30 or not cutoff<=min(clock,checked)<=max(clock,checked)<opening:
                raise ValueError("Clock mismatch")
            n.publish(path,dict(pin=PIN,day=day["date"],hits=hits,checked=checked.isoformat(),
                                pick=bool(hits and i>=unlock)))
        if not path.exists():
            result.append(dict(row,status="missed" if now>=opening else "waiting"))
            continue
        call = n.load(path)
        hits = call["hits"]
        if (call["pin"]!=PIN or call["day"]!=day["date"] or
                not cutoff<=n.parse_timestamp(call["checked"])<opening or
                call["pick"]!=bool(hits and i>=unlock) or
                hits!=select([(h["title"],h["url"],h["published"],h["received"]) for h in hits],cutoff)):
            raise ValueError("Invalid call")
        if not call["pick"]:
            result.append(dict(row,status="cooldown" if hits else "no qualifying report"))
            continue
        unlock = i+5
        row["headline"] = hits[0]["title"]
        pending.append((row,day,path,call))
        result.append(row)
    for row,day,path,call in pending:
        now = n.utc_now()
        opening = stamp(day,"open")
        a,b = opening+5*n.MIN,stamp(day,"close")-10*n.MIN
        outcome = path.with_suffix(".quotes")
        due = b+16*n.MIN
        if online and now>=due and not outcome.exists():
            market = market or n.clients()[1]
            quotes = {k:n.latest(market,t,["ITA","XLI"]) for k,t in (("first",a),("last",b))}
            n.publish(outcome,dict(call=n.digest(call),quotes=quotes,checked=n.utc_now().isoformat()))
        if outcome.exists():
            saved = n.load(outcome)
            if saved["call"]!=n.digest(call) or not due<=n.parse_timestamp(saved["checked"])<=n.utc_now():
                raise ValueError("Invalid outcome")
            row.update(compare(a,b,saved["quotes"]))
        else:
            row.update(status="pending")
    return result


if __name__=="__main__":
    database = n.Settings.from_env().database_path
    while n.utc_now()<stamp(PLAN["days"][-1],"close")+1440*n.MIN:
        try:
            rows = report(Path.cwd(),database,True)
            print(n.utc_now(),len(rows),[r["status"] for r in rows],flush=True)
        except Exception as exc:
            print(n.utc_now(),type(exc).__name__,flush=True)
        sleep(180)
