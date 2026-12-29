"""Secondary headlines with no explicit ticker. Never submit orders."""
import re
from pathlib import Path
from analysis import delayed_news as n

ISSUERS = {"Apple":"AAPL","Alphabet":"GOOGL","CVS Health":"CVS",
           "Akamai Technologies":"AKAM","The Cooper Companies":"COO"}
ROOT = Path("research_runs/named-purchases")
ENTRY = n.parse_timestamp("2026-12-29T19:15Z")
END = n.parse_timestamp("2026-12-29T20:50Z")


def parse(title):
    hit = re.fullmatch(r"(Rep\.|Sen\.) ([A-Za-z.' -]{2,60}?) (?:Adds To (.+?) Position Again|Buys (.+?) Stock), Buying Up To \$([1-9]\d{0,2}(?:,\d{3})+) - Benzinga",title)
    if not hit:
        return None
    name = hit[3] or hit[4]
    if name in ISSUERS:
        return dict(issuer=name,proxy=ISSUERS[name],speaker=hit[1]+" "+hit[2],
                    ceiling=int(hit[5].replace(",","")),ambiguous=name=="Alphabet")


def receipts(database,now):
    hits = {}
    with n.closing(n.sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        for title,p,t in db.execute("""SELECT title,published_at,retrieved_at FROM event_versions
             WHERE title LIKE '%Buying Up To%' ORDER BY retrieved_at,id"""):
            row = parse(title)
            if not row or not p:
                continue
            pub,seen = map(n.parse_timestamp,(p,t))
            if pub and seen and pub<=seen<=now:
                hits.setdefault((title,p),dict(row,published=p,received=t,headline=title,
                                delay_min=round((seen-pub).total_seconds()/60,2)))
    return list(hits.values())


def register():
    now = n.utc_now()
    rows = [r for r in receipts(n.Settings.from_env().database_path,now)
            if r["published"].startswith("2026-12-29") and r["delay_min"]<=360]
    if sorted(r["proxy"] for r in rows)!=["AAPL","GOOGL"] or n.utc_now()>=ENTRY:
        raise ValueError("Unexpected picks or deadline")
    call = dict(rows=rows,entry=ENTRY.isoformat(),end=END.isoformat(),
                rule="Equal slots vs SPY using purchase_quotes.evaluate, require both entries for paired result",
                recorded=n.utc_now().isoformat())
    n.publish(ROOT/"call.json",call)
    print(n.digest(call),[(r["proxy"],r["delay_min"]) for r in rows])

PIN = "8581977b990361f05b6d411c64ae8b03ca3e51214bb74063a4c5851671ec5eb2"


def report(root,market=None):
    call = n.load(root/ROOT/"call.json")
    if n.digest(call)!=PIN or n.parse_timestamp(call["recorded"])>=ENTRY:
        raise ValueError("Invalid call")
    names = [r["proxy"] for r in call["rows"]]
    raw = {}
    for key,at in (("first",ENTRY),("last",END)):
        path = root/ROOT/(key+".json")
        due = at+16*n.MIN
        now = n.utc_now()
        if now<due or (not path.exists() and market is None):
            return dict(status="pending",due=due.isoformat())
        if not path.exists():
            quotes = n.latest(market,at,names)
            n.publish(path,dict(pin=PIN,key=key,checked=n.utc_now().isoformat(),quotes=quotes))
        row = n.load(path)
        if row["pin"]!=PIN or row["key"]!=key or not due<=n.parse_timestamp(row["checked"])<=n.utc_now():
            raise ValueError("Invalid quotes")
        raw[key] = row["quotes"]
    result = n.replay(names,ENTRY,END,raw)
    if result["entered"]!=2 or result["gap_pp"] is None:
        return dict(status="unpaired",entered=result["entered"])
    return dict(status="measured",gap_pp=result["gap_pp"])


if __name__=="__main__":
    from time import sleep
    market = n.clients()[1]
    while n.utc_now()<END+24*60*n.MIN:
        try:
            result = report(Path.cwd(),market)
            print(n.utc_now(),result,flush=True)
            if result["status"]!="pending":
                break
            sleep(max(1,min(600,(n.parse_timestamp(result["due"])-n.utc_now()).total_seconds())))
        except Exception as exc:
            print(type(exc).__name__,flush=True)
            sleep(120)
