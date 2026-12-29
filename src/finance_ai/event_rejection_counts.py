"""Review the latest classified version of each event without changing any gate."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
import json
import re
import sqlite3

from .timeutils import isoformat, utc_now

QUOTE = re.compile(r"[A-Z0-9.]+ (?:lacks a valid liquidity snapshot|quote is stale|spread exceeds [0-9]+ bps)")


def reason(text):
    for prefix, label in (
            ("event is stale", "Timing"), ("publication timestamp", "Timing"),
            ("impact score", "Low impact"), ("no deterministic", "Unmapped"),
            ("event is not confirmed", "Unconfirmed"), ("novelty is unsupported", "No surprise"),
            ("one or more mapped", "Outside universe"), ("direction remains", "Ambiguous")):
        if text.startswith(prefix):
            return label
    return "Quotes" if QUOTE.fullmatch(text) else "Other"


def summarize(rows):
    events = defaultdict(list)
    for provider,event,version,label,reasons in rows:
        events[provider,event,version].append((label,json.loads(reasons)))
    sources = defaultdict(Counter)
    for (provider,_,_), decisions in events.items():
        counts = sources[provider]
        counts["Events"] += 1
        if any(label in ("LONG_CANDIDATE","SHORT_CANDIDATE") for label,_ in decisions):
            counts["Directional"] += 1
            continue
        reasons = {reason(text) for _,items in decisions for text in items}
        counts.update(reasons or {"Other"})
        if reasons=={"Quotes"}:
            counts["Quotes only"] += 1
    columns = ("Events","Directional","Timing","Low impact","Unmapped","Unconfirmed",
               "No surprise","Outside universe","Quotes","Quotes only","Ambiguous","Other")
    return [{"Source":p,**{k:c[k] for k in columns}} for p,c in
            sorted(sources.items(),key=lambda item:(-item[1]["Events"],item[0]))]


def audit(path,now=None):
    end = now or utc_now()
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        return summarize(db.execute("""
            WITH ranked AS (
                SELECT event_id,event_version,label,gate_reasons_json,
                    dense_rank() OVER (PARTITION BY event_id ORDER BY event_version DESC) AS position
                FROM research_theses WHERE created_at>=? AND created_at<=?
                    AND classifier_version LIKE 'conservative-rules-%'
            )
            SELECT e.provider,r.event_id,r.event_version,r.label,r.gate_reasons_json
            FROM ranked r JOIN events e ON e.id=r.event_id WHERE position=1
        """,(isoformat(end-timedelta(days=7)),isoformat(end))))
