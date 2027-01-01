"""Hourly secondary RSS search for company-first political support. Review only."""
from datetime import timedelta
from pathlib import Path
from time import sleep
import sys
from urllib.parse import urlsplit
from analysis.company_first import match
from analysis.disclosed_purchases import END, paused_until, fetch_rss, load, publish, utc_now, parse_timestamp
from analysis.praise_yield import headline

BASE = Path("research_runs/company-first-rss-v1")
QUERY = ('(Trump OR Senator OR "Rep." OR "Sen.") ("backed by" OR "endorsed by" OR "praised by" '
         'OR "supported by" OR "backing from" OR "support from" OR "praise from" OR "endorsement from") '
         '(Nvidia OR Intel OR Tesla OR Microsoft OR Apple OR Amazon OR AMD OR Google OR Boeing OR Pfizer '
         'OR Caterpillar OR "General Motors" OR "Lockheed Martin" OR Alphabet OR "Meta Platforms" OR Ford) when:1d')


def hourly(root,now):
    path = root/BASE/now.strftime("%Y%m%dT%HZ.json")
    if now>=END or path.exists() or paused_until(root,now):
        return
    rows = fetch_rss(root,QUERY)
    checked = utc_now()
    if not now<=checked<min(END,now+timedelta(minutes=2)):
        raise ValueError("Late search")
    hits = []
    for r in rows:
        if not match(r.title) or not r.published_at or not now-timedelta(days=1)<=r.published_at<=now<=r.retrieved_at<=checked:
            continue
        url = urlsplit(r.canonical_url)
        if url.scheme=="https" and url.hostname:
            hits.append(dict(title=r.title,url=r.canonical_url,published=r.published_at.isoformat()))
    publish(path,dict(query=QUERY,started=now.isoformat(),checked=checked.isoformat(),scanned=len(rows),hits=hits))


def review(root,now):
    found = {}
    last = None
    for path in sorted((root/BASE).glob("*.json")):
        data = load(path)
        start,end = map(parse_timestamp,(data["started"],data["checked"]))
        if (data["query"]!=QUERY or start.strftime("%Y%m%dT%HZ.json")!=path.name or
                not start<=end<=now or end>=min(END,start+timedelta(minutes=2)) or
                data["scanned"]<len(data["hits"])):
            raise ValueError("Invalid search")
        last = (end,data["scanned"])
        for hit in data["hits"]:
            info = match(hit["title"])
            pub = parse_timestamp(hit["published"])
            url = urlsplit(hit["url"])
            if not info or not start-timedelta(days=1)<=pub<=start or url.scheme!="https" or not url.hostname:
                raise ValueError("Invalid receipt")
            key = (headline(hit["title"]),pub)
            found.setdefault(key,dict(Company=info["symbol"],Speaker=info["speaker"],Headline=hit["title"],
                                      Published=hit["published"],Received=data["checked"],Source=hit["url"]))
    return last,list(reversed(found.values()))


if __name__=="__main__":
    while utc_now()<END:
        try:
            hourly(Path.cwd(),utc_now())
            last,hits = review(Path.cwd(),utc_now())
            print(utc_now(),last,len(hits),flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(3600)
