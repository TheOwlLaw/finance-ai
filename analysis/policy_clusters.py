"""Exploratory policy headline clusters. A report is not confirmation or an order."""
from contextlib import closing
from datetime import timedelta
import re
import sqlite3

from finance_ai.config import Settings
from finance_ai.timeutils import parse_timestamp


def topic(title):
    text = " ".join(title.lower().split()).rsplit(" - ", 1)[0]
    if re.search(r"[?]|\b(?:not|never|denies|may|might|could|if|expected|plans|rumor)\b", text):
        return None
    if re.match(r"^(?:president )?trump (?:signs|signed|has signed) (?:(?:a|the|new|sweeping|first|bipartisan|major) ){0,4}farm bill\b", text):
        return "farm_bill_signed"
    if re.match(r"^(?:president )?trump announces (?:us[- ]china|china) trade truce extension\b", text):
        return "china_truce_extended"
    if re.match(r"^(?:trump administration says )?(?:the )?u\.?s\.? and china (?:have )?agreed to extend (?:their |the )?trade truce\b", text):
        return "china_truce_extended"
    return None


def clusters(rows):
    active, result, seen = {}, [], set()
    for url, title, receipt, publication in rows:
        if not url or url in seen:
            continue
        seen.add(url)
        key = topic(title)
        now, stamp = parse_timestamp(receipt), parse_timestamp(publication)
        if not key or not now or not stamp or not timedelta() <= now - stamp <= timedelta(hours=6):
            continue
        if key not in active or now - active[key]["first"] >= timedelta(days=1):
            active[key] = dict(topic=key, first=now, reports=0)
            result.append(active[key])
        active[key]["reports"] += 1
    return result


if __name__ == "__main__":
    uri = Settings.from_env().database_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("""
            SELECT e.canonical_url,v.title,v.retrieved_at,v.published_at
            FROM events e JOIN event_versions v ON e.id=v.event_id
            WHERE v.version=1 AND v.authority='secondary_news'
            AND CASE WHEN json_valid(v.source_metadata_json) THEN json_extract(v.source_metadata_json,'$.transport')='google_news_rss_fallback' END
            ORDER BY v.retrieved_at,v.id""")
        for group in clusters(rows):
            print(group["first"].isoformat(), group["topic"], group["reports"])
