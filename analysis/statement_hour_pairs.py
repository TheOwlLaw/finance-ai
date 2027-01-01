"""Independent paired comparison of broad statement RSS queries, no orders."""
from pathlib import Path
import re
from urllib.parse import urlsplit
from types import SimpleNamespace
import sys
from time import sleep
from analysis.world_news_pairs import fresh, STEP, COUNT, LABELS, summary, load, news_sources, Settings
from analysis.forecast_watch import publish
from finance_ai.official_statements import NAMES, classify
from finance_ai.timeutils import parse_timestamp, utc_now

START = parse_timestamp("2026-12-29T10:15Z")
BASE = Path("research_runs/statement-hour-pairs-v1")


def attributed_stock(title,url):
    """A strict subset for manual verification. Never infer support from a name."""
    link = urlsplit(url)
    if link.scheme!="https" or not link.hostname or link.username or link.password:
        return None
    return stock_wording(title)


def stock_wording(title):
    text = " ".join(title.split())
    if text.count(" - ")>1:
        return None
    headline = text.rsplit(" - ",1)[0]
    candidate = classify(headline)
    if not candidate or candidate["subject"]!="Stock":
        return None
    if not re.search(r"\b(?:stock|shares)[.!]?$",headline,re.I):
        return None
    if re.search(r"\b(?:fake|satire|hoax|debunked|correction|parody|rumou?r|false)\b|\?",text,re.I):
        return None
    return candidate


def verify(record):
    if record.get("evidence_version")!=1:
        if record["slot"]!=0 or "evidence_version" in record:
            raise ValueError("Unknown statement evidence")
        return
    anchor = parse_timestamp(record["anchor"])
    for label,keys in record["hits"].items():
        if "coverage" in record:
            counts = record["coverage"][label]
            if (not len(keys)<=counts["dated"]<=counts["selected"]<=75
                    or (counts["selected"] and not counts["dated"])):
                raise ValueError("Invalid search coverage")
        items = record["details"][label]
        if sorted(items)!=keys:
            raise ValueError("Missing receipts")
        for key,item in items.items():
            row = SimpleNamespace(title=item["title"],canonical_url=item["url"],
                                  published_at=parse_timestamp(item["published"]),
                                  retrieved_at=parse_timestamp(item["received"]))
            if row.retrieved_at>parse_timestamp(record["end"]) or identify([row],anchor)!={key:item}:
                raise ValueError("Inconsistent statement evidence")


def identify(rows,anchor):
    found = {}
    for row in rows:
        keys = fresh([row],anchor)
        if not keys or keys[0] in found:
            continue
        title = row.title.rsplit(" - ",1)[0]
        names = sorted({s for name,s in NAMES.items() if re.search(
            r"(?<!\w)"+re.escape(name)+r"(?!\w)",title,re.I)})
        url = getattr(row,"canonical_url","")
        found[keys[0]] = dict(title=row.title,url=url,stock=attributed_stock(row.title,url),symbols=names,support=bool(classify(title)),
                             published=row.published_at.isoformat(),received=row.retrieved_at.isoformat())
    return found


def capture(slot):
    path = BASE/f"{slot:03}.json"
    anchor = utc_now()
    if path.exists() or not 0<=slot<COUNT or (anchor-START)//STEP!=slot:
        return
    adapter = news_sources(Settings.from_env().user_agent)[1]
    if adapter.name!="Market-Moving Statements":
        raise ValueError("Wrong provider")
    query = adapter.query
    record = dict(evidence_version=1,anchor=anchor.isoformat(),slot=slot,query=query,hits={},details={},coverage={})
    for label in (LABELS if slot%2==0 else LABELS[::-1]):
        adapter.query = query+(" when:1h" if label=="hour" else "")
        try:
            rows = adapter._fetch_rss_fallback(RuntimeError())
            dated = sum(r.published_at is not None for r in rows)
            record["coverage"][label] = dict(selected=len(rows),dated=dated)
            if rows and not dated:
                raise ValueError("No publication times in nonempty feed")
            data = identify(rows,anchor)
            record["details"][label] = data
            record["hits"][label] = sorted(data)
        except Exception as exc:
            record["error"] = type(exc).__name__
            break
    record["end"] = utc_now().isoformat()
    publish(path,record)


def report(records,elapsed):
    for record in records:
        verify(record)
    result = {"fresh":summary(records,elapsed,origin=START)}
    for kind in ("symbols","support"):
        subset = []
        for row in records:
            hits = {label:[k for k in keys if row["details"][label][k][kind]]
                    for label,keys in row["hits"].items()}
            subset.append(dict(row,hits=hits))
        result[kind] = summary(subset,elapsed,origin=START)
    verified = [row for row in records if row.get("evidence_version")==1]
    subset = [dict(row,hits={label:[k for k in keys if row["details"][label][k]["stock"]]
                              for label,keys in row["hits"].items()}) for row in verified]
    counts = summary(subset,elapsed,origin=START)
    result["explicit_stock"] = {k:counts[k] for k in ("paired","standard_only","hour_only","both")}
    return result


if __name__=="__main__":
    while True:
        slot = (utc_now()-START)//STEP
        if "--watch" in sys.argv and 0<=slot<COUNT:
            capture(slot)
        records = [load(p) for p in BASE.glob("*.json")]
        print(utc_now(),report(records,min(COUNT,max(0,slot+1))),flush=True)
        if "--watch" not in sys.argv or slot>=COUNT-1:
            break
        sleep(max(1,(START+max(0,slot+1)*STEP-utc_now()).total_seconds()))
