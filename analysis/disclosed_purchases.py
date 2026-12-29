"""Independent review of an additional secondary headline format."""
from datetime import timedelta
from pathlib import Path
import sys
from time import sleep
from urllib.parse import urlsplit
from urllib.error import HTTPError
from email.utils import parsedate_to_datetime

from analysis.forecast_watch import publish
from analysis.purchase_search import GdeltNewsAdapter, load, parse_timestamp, utc_now
from finance_ai.official_statements import purchase, suffix_purchase

QUERY = 'site:marketbeat.com "Stock Purchase Disclosed by" when:7d'
END = parse_timestamp("2027-01-28T00:00Z")
BASE = Path("research_runs/disclosed-purchases-v1")


def match(title):
    text = " ".join(title.split())
    marker = " Stock Purchase Disclosed by "
    if text.count(marker)!=1 or marker not in text.rsplit(" - ",1)[0]:
        return None
    changed = text.replace(marker," Stock Purchase Revealed by ")
    return purchase(changed) or suffix_purchase(changed)


def overlaps(rows, archive):
    """Classify prior collector coverage at receipt, without inferring transaction IDs."""
    result = []
    for row in rows:
        matches = []
        for prior in archive:
            if prior["symbol"] != row["symbol"]:
                continue
            seen = parse_timestamp(prior["observed"])
            if not row["received"]-timedelta(days=7) <= seen < row["received"]:
                continue
            same = prior["speaker"].casefold() == row["reported_name"].casefold()
            published = parse_timestamp(prior["published"])
            rank = 2 if same and published == row["published"] else int(same)
            matches.append(rank)
        best = max(matches,default=-1)
        label = {2:"Same name and publication time",1:"Same name only",
                 0:"Different name",-1:"No earlier ticker match"}[best]
        result.append(dict(row,prior_coverage=label))
    return result


def paused_until(root,now):
    pauses = (root/BASE/"backoff").glob("*.pause")
    latest = max((parse_timestamp(load(f)["until"]) for f in pauses),default=now)
    return latest if latest > now and now < END else None


def fetch_rss(root,query):
    pauses = root/BASE/"backoff"
    try:
        return GdeltNewsAdapter("Research",query,"FinanceAI/1.0")._fetch_rss_fallback(RuntimeError())
    except HTTPError as error:
        if error.code == 429:
            failed = utc_now()
            until = failed+timedelta(minutes=30)
            retry = (error.headers or {}).get("Retry-After","")
            if retry:
                try:
                    requested = (failed+timedelta(seconds=int(retry)) if retry.isdigit()
                                 else parsedate_to_datetime(retry))
                    until = max(until,requested)
                except (ValueError,TypeError,OverflowError):
                    pass
            publish(pauses/failed.strftime("%Y%m%dT%H%M%S%f.pause"),dict(until=until.isoformat()))
        raise


def diagnostics(rows,now):
    eligible = [r for r in rows if r.published_at and now-timedelta(days=7)<=r.published_at<=now
                and now<=r.retrieved_at<END and urlsplit(r.canonical_url).scheme=="https"
                and urlsplit(r.canonical_url).hostname]
    extra = []
    for r in eligible:
        if match(r.title):
            continue
        hit = purchase(r.title) or suffix_purchase(r.title)
        if hit:
            extra.append(dict(symbol=hit["symbol"],speaker=hit["speaker"],
                              published=r.published_at.isoformat(),received=r.retrieved_at.isoformat()))
    return dict(total=len(rows),eligible=len(eligible),other=extra,
                newest=max(r.published_at for r in eligible).isoformat() if eligible else None,
                matched=sum(bool(match(r.title)) for r in eligible),
                timely=sum(r.retrieved_at-r.published_at<=timedelta(hours=6) for r in eligible))


def latest_search(root,now):
    files = list((root/BASE).glob("*.json"))
    if not files:
        return None
    data = load(max(files,key=lambda p:p.stem))
    if "diagnostics" not in data:
        return None
    at = parse_timestamp(data["anchor"])
    stats = data["diagnostics"]
    if (data["query"]!=QUERY or at>now or not 0<=stats["matched"]+len(stats["other"])<=stats["eligible"]<=stats["total"]
            or not 0<=stats["timely"]<=stats["eligible"]):
        raise ValueError("Invalid search audit")
    return dict(stats,anchor=at)


def hourly(root,now):
    if now>=END:
        return
    path = root/BASE/now.strftime("%Y%m%dT%HZ.json")
    if path.exists():
        return
    if paused_until(root,now):
        return
    rows = list(fetch_rss(root,QUERY))
    hits = []
    for row in rows:
        if not match(row.title) or not row.published_at:
            continue
        url = urlsplit(row.canonical_url)
        if url.scheme!="https" or not url.hostname:
            continue
        if now-timedelta(days=7)<=row.published_at<=now<=row.retrieved_at<END:
            hits.append(dict(title=row.title,url=row.canonical_url,
                             published=row.published_at.isoformat(),seen=row.retrieved_at.isoformat()))
    publish(path,dict(query=QUERY,anchor=now.isoformat(),hits=hits,diagnostics=diagnostics(rows,now)))


def review(root,now):
    return coverage(root,now)[0]


def coverage(root,now):
    anchors = []
    first = {}
    for path in sorted((root/BASE).glob("*.json")):
        data = load(path)
        t = parse_timestamp(data["anchor"])
        if data["query"]!=QUERY or t.strftime("%Y%m%dT%HZ.json")!=path.name or t>now:
            raise ValueError("Unexpected snapshot")
        if t>=END or t.utcoffset()!=timedelta(0):
            raise ValueError("Invalid search anchor")
        anchors.append(t)
        for row in data["hits"]:
            hit = match(row["title"])
            seen,pub = parse_timestamp(row["seen"]),parse_timestamp(row["published"])
            url = urlsplit(row["url"])
            if (not hit or url.scheme!="https" or not url.hostname or not
                    t-timedelta(days=7)<=pub<=t<=seen<=now or seen>=END):
                raise ValueError("Invalid headline receipt")
            key = hit["speaker"],hit["symbol"],pub
            if key not in first or seen<first[key]["received"]:
                first[key] = dict(symbol=hit["symbol"],reported_name=hit["speaker"],
                                  published=pub,received=seen,within_6h=seen-pub<=timedelta(hours=6),
                                  source=row["url"],search_started=t)
    rows = sorted(first.values(),key=lambda r:r["received"],reverse=True)
    if not anchors:
        return rows,None
    start = min(anchors)
    for row in rows:
        pub = row["published"]
        anchor = row.pop("search_started")
        scans = [a for a in anchors if pub<=a<anchor]
        row["pre_tracking"] = pub<start
        row["first_search_minutes"] = None if pub<start else round(((min(scans) if scans else anchor)-pub).total_seconds()/60,2)
        row["earlier_searches"] = len(scans)
        row["receipt_seconds"] = round((row["received"]-anchor).total_seconds(),2)
    def hour(t):
        return t.replace(minute=0,second=0,microsecond=0)
    hours = {hour(t) for t in anchors}
    stop = min(hour(now),END)
    expected = max(0,(stop-hour(start))//timedelta(hours=1))
    missing = expected-sum(t<stop for t in hours)
    # Count possible publication times with a fully elapsed six-hour
    # deadline and no saved search in that interval. Include the open gap.
    through = min(now,END)
    window = timedelta(hours=6)
    gaps = [b-a for a,b in zip(anchors,anchors[1:]+[through])]
    blind = sum(max(0,(gap-window).total_seconds()) for gap in gaps)
    mature = max(0,(through-start-window).total_seconds())
    live = [r for r in rows if r["published"]>=start]
    return rows,dict(start=start,latest=max(anchors),missing=missing,
                     stale=now<END and through-max(anchors)>timedelta(hours=1),
                     blind_seconds=blind,mature_seconds=mature,
                     historical=len(rows)-len(live),new=len(live),
                     timely=sum(r["within_6h"] for r in live))


if __name__=="__main__":
    while utc_now()<END:
        try:
            hourly(Path.cwd(),utc_now())
            rows = review(Path.cwd(),utc_now())
            print(utc_now(),len(rows),"reports",sum(r["within_6h"] for r in rows),"timely",flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
