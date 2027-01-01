"""Direct FTC release receipts. Never trade or infer intraday timing from RSS dates."""
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
import re
import sys
from time import sleep
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from finance_ai.providers.feeds import fetch_bytes
from finance_ai.strategy_experiment import NY
from finance_ai.official_deals import REGULATED
from analysis.praise_forward import CAL, PEER, STOP, measure, parse_timestamp, session, utc_now, Settings, digest, load
from analysis.forecast_watch import publish

URL = "https://www.ftc.gov/feeds/press-release.xml"
BASE = Path("research_runs/ftc-direct-v1")
START = parse_timestamp("2026-12-29T14:00Z")
NAMES = {**REGULATED,"Roblox":"RBLX"}
PEERS = {**PEER,"RBLX":"XLC"}
ACTION = re.compile(r"\b(?:sue[sd]?|charges?|settle\w*|to pay|orders?|penalt\w*|bans?)\b",re.I)


def parse(payload):
    channel = ET.fromstring(payload)
    items = channel.findall("channel/item")
    if channel.tag!="rss" or not items:
        raise ValueError("Missing FTC releases")
    result = []
    for item in items:
        url = (item.findtext("link") or "").strip()
        parts = urlsplit(url)
        title = " ".join((item.findtext("title") or "").split())
        date = parsedate_to_datetime(item.findtext("pubDate") or "")
        if (parts.scheme!="https" or parts.netloc!="www.ftc.gov" or not title or not date.tzinfo
                or not parts.path.startswith("/news-events/news/press-releases/")):
            raise ValueError("Unexpected FTC item")
        result.append(dict(title=title,url=url,date=date.date().isoformat()))
    return result


def capture(root):
    now = utc_now()
    folder = root/BASE/"feeds"
    path = folder/(now.strftime("%Y%m%dT%H")+str(now.minute//15)+".json")
    if now>=STOP or path.exists():
        return
    rows = parse(fetch_bytes(URL,Settings.from_env().user_agent,attempts=1))
    checked = utc_now()
    if now<=checked<min(STOP,now+timedelta(minutes=2)):
        publish(path,dict(checked=checked.isoformat(),items=rows))


def track(records,now):
    urls,used = set(),set()
    events,headlines = [],[]
    last = None
    for record in records:
        t = parse_timestamp(record["checked"])
        if t>now or t>=STOP or (last and last>t):
            raise ValueError("Invalid receipt")
        baseline = last is None or t<START
        last = t
        for item in record["items"]:
            if item["url"] in urls:
                continue
            urls.add(item["url"])
            title = item["title"]
            names = {s for n,s in NAMES.items() if re.search(r"\b"+re.escape(n)+r"\b",title)}
            if len(names)!=1 or not ACTION.search(title):
                continue
            symbol, = names
            status = "Baseline" if baseline else "Review only"
            if not baseline and symbol in PEERS and item["date"]==t.astimezone(NY).date().isoformat():
                start,end = session(CAL,t)
                key = symbol,end.date()
                if key not in used:
                    used.add(key)
                    events.append(dict(symbol=symbol,peer=PEERS[symbol],receipt=t.isoformat(),
                                       identity=digest(item),start=start.isoformat(),end=end.isoformat()))
                    status = "Tracked"
            headlines.append({"Stock":symbol,"Release date":item["date"],"Received UTC":t.isoformat(),
                              "Status":status,"Headline":title,"Source":item["url"]})
    return last,len(urls),headlines,events


def report(root,now,write=False):
    files = sorted((root/BASE/"feeds").glob("*.json"))
    last,count,news,events = track((load(p) for p in files),now)
    return last,count,news,measure(root/BASE/"quotes",events,now,write)


if __name__=="__main__":
    while utc_now()<STOP+timedelta(days=7):
        try:
            capture(Path.cwd())
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),"fetch",type(exc).__name__,flush=True)
        try:
            last,count,news,rows = report(Path.cwd(),utc_now(),True)
            print(last,count,len(news),len(rows),flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
