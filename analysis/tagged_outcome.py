"""December 29 paired news continuation test. No broker orders."""
from contextlib import closing
from pathlib import Path
import sqlite3
from statistics import mean

from analysis.news_continuation import MIN, score, clients
from analysis.tagged_minute import BASE, PIN, WINDOW, OPEN, CLOSE, archive_path, digest, watchlist
from finance_ai.afternoon_breadth import load
from finance_ai.timeutils import parse_timestamp, utc_now

DUE = CLOSE+16*MIN
FILE = BASE.parent/"continuation.json"


def select(rows, names, opening=OPEN, closing_time=CLOSE):
    first = {}
    for article, version, symbol, created, observed in rows:
        t,p = parse_timestamp(observed),parse_timestamp(created)
        if not t or not p or symbol not in names or symbol=="SPY":
            continue
        start = t.replace(second=0,microsecond=0)+MIN
        if opening<=t and start+37*MIN<=closing_time and p<=t<=p+WINDOW:
            key = t,article,version,p,start
            if symbol not in first or key<first[symbol]:
                first[symbol] = key
    return first


def pair(a,b):
    return {s:dict(identity=digest([a[s][1],a[s][2],a[s][3].isoformat()]),
                   minute=a[s][4].isoformat(),trader=b[s][4].isoformat())
            for s in sorted(a.keys() & b.keys()) if a[s][1:4]==b[s][1:4]}


def selection(root,database,*,opening=OPEN,closing_time=CLOSE,folder=BASE):
    names = watchlist(root)
    if digest(sorted(names))!=PIN:
        raise ValueError("Changed watchlist")
    def read(path):
        with closing(sqlite3.connect(archive_path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db:
            return select(db.execute("""SELECT article,version,symbols,created,observed FROM stories
                         WHERE rowid IN (SELECT min(rowid) FROM stories WHERE article!=''
                         AND article NOT GLOB '*[^0-9]*' GROUP BY article)"""),names,opening,closing_time)
    return pair(read(root/folder),read(database))


def replay(pairs,raw):
    rows = []
    for s,item in pairs.items():
        values = {}
        for name in ("minute","trader"):
            t = parse_timestamp(item[name])
            if not OPEN<t or t+37*MIN>CLOSE:
                raise ValueError("Outside session")
            first,after = score(raw[item[name]],s,t)
            values[name] = after if first>0 else -after if first<0 else 0.
        rows.append(dict(symbol=s,**values,difference=values["minute"]-values["trader"]))
    return rows


def timing(pairs, rows):
    """Separate actual receipt order from collector identity."""
    earlier = []
    later = []
    minute_first = 0
    for row in rows:
        item = pairs[row["symbol"]]
        a,b = (parse_timestamp(item[k]) for k in ("minute","trader"))
        if a == b:
            continue
        minute_first += int(a < b)
        early,late = ("minute","trader") if a < b else ("trader","minute")
        earlier.append(row[early])
        later.append(row[late])
    return dict(minute_first=minute_first,trader_first=len(earlier)-minute_first,
                ties=len(rows)-len(earlier),
                earlier_pp=mean(earlier) if earlier else None,
                later_pp=mean(later) if later else None)


def partition(pairs, raw):
    rows, gaps = [], {}
    for symbol,item in pairs.items():
        try:
            rows.extend(replay({symbol:item},raw))
        except ValueError as exc:
            if str(exc)!="Missing or misaligned minute":
                raise
            gaps[symbol] = []
            for label in ("minute","trader"):
                key = item[label]
                expected = [parse_timestamp(key)+i*MIN for i in range(37)]
                for name in (symbol,"SPY"):
                    actual = [parse_timestamp(b["t"]) for b in raw[key][name]]
                    if actual!=sorted(set(actual)) or not set(actual)<=set(expected):
                        raise ValueError("Unexpected minute timestamps")
                    if actual!=expected:
                        gaps[symbol].append([label,name,len(expected)-len(actual)])
    return rows,gaps


def report(root,database,write=False):
    now = utc_now()
    if now<DUE:
        return dict(status="pending")
    path = root/FILE
    partial = path.with_name("continuation-partial.json")
    if not write and not path.exists() and partial.exists():
        path = partial
    if not path.exists() and not write:
        return dict(status="awaiting archive")
    pairs = selection(root,database)
    if not path.exists():
        from analysis.forecast_watch import publish
        broker,market = clients()
        checked = parse_timestamp(broker.clock()["timestamp"])
        if market.feed!="sip" or checked<DUE or abs((utc_now()-checked).total_seconds())>30:
            raise ValueError("Unverified clock or feed")
        batches = {}
        for s,item in pairs.items():
            for label in ("minute","trader"):
                batches.setdefault(item[label],set()).add(s)
        raw = {key:market.adjusted_minutes_batch(sorted(names|{"SPY"}),key,
                (parse_timestamp(key)+36*MIN).isoformat()) for key,names in batches.items()}
        rows,gaps = partition(pairs,raw)
        if gaps:
            path = partial
        publish(path,dict(checked=checked.isoformat(),pairs=pairs,raw=raw,rows=rows,gaps=gaps))
    saved = load(path)
    if not DUE<=parse_timestamp(saved["checked"])<=utc_now() or saved["pairs"]!=pairs:
        raise ValueError("Changed receipt basis")
    rows,gaps = partition(pairs,saved["raw"])
    if gaps!=saved.get("gaps",{}) or bool(gaps)!=(path==partial):
        raise ValueError("Changed coverage")
    if rows!=saved["rows"]:
        raise ValueError("Score mismatch")
    return dict(gaps=gaps,status="partial" if gaps else "scored" if rows else "no matched receipts",rows=rows,timing=timing(pairs,rows),
                mean_pp=mean(r["difference"] for r in rows) if rows else None)


if __name__=="__main__":
    from finance_ai.config import Settings
    from time import sleep
    while utc_now()<DUE+7*1440*MIN:
        try:
            result = report(Path.cwd(),Settings.from_env().database_path,True)
            print(utc_now(),result["status"],flush=True)
            if result["status"]!="pending":
                break
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(min(1800,max(60,(DUE-utc_now()).total_seconds())))
