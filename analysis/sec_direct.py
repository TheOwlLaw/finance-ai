"""Direct SEC press releases. Research only, with a separate first-scan baseline."""
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
import re
from time import sleep
import sys
from xml.etree import ElementTree as ET
from urllib.parse import urlsplit

from analysis.ftc_direct import NAMES, PEERS, fetch_bytes, CAL, STOP, Settings, parse_timestamp, utc_now
from analysis.praise_forward import session, digest, measure, load
from analysis.forecast_watch import publish

URL = "https://www.sec.gov/news/pressreleases.rss"
ROOT = Path("research_runs/sec-direct-v1")
START = parse_timestamp("2026-12-29T14:10Z")
ISSUERS = {**NAMES,"Apple Inc.":"AAPL","Microsoft Corporation":"MSFT","Alphabet Inc.":"GOOGL"}
FORM = re.compile(r"^SEC (?:Charges|Sues|Settles Charges (?:With|Against)) ("+
                  "|".join(re.escape(n) for n in sorted(ISSUERS,key=len,reverse=True))+
                  r")(?= (?:With|For|Over|in Connection With) |$)",re.I)
SYMBOLS = {k.casefold():v for k,v in ISSUERS.items()}


def target(title):
    m = FORM.match(title)
    if not m or re.search(r"[?]|\b(?:dismissed|withdrawn|corrected|former)\b",title,re.I):
        return None
    return SYMBOLS[m[1].casefold()]


def parse(payload):
    rows = []
    for item in ET.fromstring(payload).findall("channel/item"):
        title = " ".join((item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        u = urlsplit(link)
        when = parsedate_to_datetime(item.findtext("pubDate") or "")
        if (not title or not when.tzinfo or u.scheme!="https" or u.netloc!="www.sec.gov"
                or not u.path.startswith(("/newsroom/press-releases/","/news/press-release/"))):
            raise ValueError("Invalid SEC release")
        rows.append(dict(title=title,url=link,published=when.isoformat()))
    if not rows:
        raise ValueError("Empty SEC feed")
    return rows


def capture(root):
    now = utc_now()
    path = root/ROOT/"feeds"/(now.strftime("%Y%m%dT%H")+str(now.minute//15)+".json")
    if now>=STOP or path.exists():
        return
    items = parse(fetch_bytes(URL,Settings.from_env().user_agent,attempts=1))
    checked = utc_now()
    if now<=checked<min(STOP,now+timedelta(minutes=2)):
        publish(path,dict(checked=checked.isoformat(),items=items))


def track(records,now):
    seen,used = set(),set()
    news,events = [],[]
    last = newest = None
    for record in records:
        t = parse_timestamp(record["checked"])
        if t>now or t>=STOP or (last and last>t):
            raise ValueError("Invalid SEC receipt")
        initial = last is None
        last = t
        for item in record["items"]:
            p = parse_timestamp(item["published"])
            if p>t or item["url"] in seen:
                continue
            seen.add(item["url"])
            newest = max(p,newest or p)
            symbol = target(item["title"])
            if not symbol:
                continue
            status = "Baseline" if initial else "Review only"
            if not initial and START<=p and t-p<=timedelta(minutes=30) and symbol in PEERS:
                start,end = session(CAL,t)
                key = symbol,end.date()
                if key not in used:
                    used.add(key)
                    events.append(dict(symbol=symbol,peer=PEERS[symbol],receipt=t.isoformat(),
                                       identity=digest(item),start=start.isoformat(),end=end.isoformat()))
                    status = "Tracked"
            news.append({"Company":symbol,"Status":status,"Received":t.isoformat(),
                         "Headline":item["title"],"Source":item["url"]})
    return last,newest,len(seen),news,events


def report(root,now,write=False):
    files = sorted((root/ROOT/"feeds").glob("*.json"))
    last,newest,count,news,events = track((load(p) for p in files),now)
    return last,newest,count,news,measure(root/ROOT/"quotes",events,now,write)


if __name__=="__main__":
    watch = "--watch" in sys.argv
    while utc_now()<STOP+timedelta(days=7):
        try:
            capture(Path.cwd())
        except Exception as exc:
            if not watch:
                raise
            print(utc_now(),"fetch",type(exc).__name__,flush=True)
        try:
            last,newest,count,news,rows = report(Path.cwd(),utc_now(),True)
            print(last,newest,count,len(news),len(rows),flush=True)
        except Exception as exc:
            if not watch:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if not watch:
            break
        sleep(900)
