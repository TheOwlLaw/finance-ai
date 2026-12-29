"""Independent review of an additional secondary headline format."""
from datetime import timedelta
from pathlib import Path
import sys
from time import sleep
from urllib.parse import urlsplit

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


def hourly(root,now):
    if now>=END:
        return
    path = root/BASE/now.strftime("%Y%m%dT%HZ.json")
    if path.exists():
        return
    rows = GdeltNewsAdapter("Research",QUERY,"FinanceAI/1.0")._fetch_rss_fallback(RuntimeError())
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
    publish(path,dict(query=QUERY,anchor=now.isoformat(),hits=hits))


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
                                  source=row["url"])
    rows = sorted(first.values(),key=lambda r:r["received"],reverse=True)
    if not anchors:
        return rows,None
    start = min(anchors)
    def hour(t):
        return t.replace(minute=0,second=0,microsecond=0)
    hours = {hour(t) for t in anchors}
    stop = min(hour(now),END)
    expected = max(0,(stop-hour(start))//timedelta(hours=1))
    missing = expected-sum(t<stop for t in hours)
    live = [r for r in rows if r["published"]>=start]
    return rows,dict(start=start,latest=max(anchors),missing=missing,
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
