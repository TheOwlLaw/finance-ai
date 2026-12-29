"""Paired RSS coverage experiment. Never publishes trading signals."""
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import sys
from time import sleep

from finance_ai.afternoon_breadth import load
from finance_ai.config import Settings
from finance_ai.providers.news import news_sources
from finance_ai.timeutils import utc_now

from finance_ai.world_news_report import START, STEP, COUNT, ROOT, LABELS, summary


def fresh(records, anchor):
    hits = set()
    for r in records:
        title = " ".join(r.title.casefold().split())
        if (title and r.published_at and r.published_at <= anchor <= r.retrieved_at
                and r.retrieved_at-r.published_at <= timedelta(minutes=15)):
            hits.add(sha256(title.encode()).hexdigest())
    return sorted(hits)


def capture(slot):
    from analysis.forecast_watch import publish
    path = ROOT / f"{slot:03}.json"
    anchor = utc_now()
    start = START + slot*STEP
    if path.exists() or not 0 <= slot < COUNT or not start <= anchor < start+STEP:
        return
    adapter = news_sources(Settings.from_env().user_agent)[0]
    if adapter.name != "Breaking World News":
        raise ValueError("Wrong source")
    query = adapter.query
    record = dict(anchor=anchor.isoformat(), query=query, slot=slot, hits={})
    batches = {}
    for label in (LABELS if slot%2==0 else LABELS[::-1]):
        adapter.query = query + (" when:1h" if label == "hour" else "")
        try:
            records = batches[label] = adapter._fetch_rss_fallback(RuntimeError())
            record["hits"][label] = fresh(records, anchor)
        except Exception as exc:
            record["error"] = type(exc).__name__
            break
    record["end"] = utc_now().isoformat()
    if "error" not in record:
        try:
            from analysis.world_news_screen import score
            from finance_ai.mapping import DeterministicMapper
            from finance_ai.research import ConservativeEventClassifier
            mapper = DeterministicMapper.from_json(Path("config/event_mappings.json"))
            record["scores"] = {k: score(rows, anchor, mapper) for k, rows in batches.items()}
            record["classifier"] = ConservativeEventClassifier.version
        except Exception as exc:
            record["screen_error"] = type(exc).__name__
    publish(path,record)


if __name__ == "__main__":
    while True:
        slot = (utc_now()-START)//STEP
        if "--watch" in sys.argv and 0 <= slot < COUNT:
            capture(slot)
        elapsed = max(0,min(COUNT,slot+1))
        print(utc_now(),summary((load(p) for p in ROOT.glob("*.json")),elapsed),flush=True)
        if "--watch" not in sys.argv or slot >= COUNT-1:
            break
        sleep(max(1,(START+max(0,slot+1)*STEP-utc_now()).total_seconds()))
