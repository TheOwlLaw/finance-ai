"""Compare read-only headline archives. Never backdate a trading decision."""
from collections import Counter
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
from statistics import median

from finance_ai.config import Settings
from finance_ai.official_statements import classify, purchase
from finance_ai.timeutils import parse_timestamp


def compare(news, main):
    starts, previous, uninterrupted, windows = {}, {}, {}, {}
    for poll_id, kind, completed in news.execute("SELECT id,kind,completed FROM polls WHERE status='ok' ORDER BY id"):
        end = parse_timestamp(completed)
        if not end:
            continue
        starts.setdefault(kind, end)
        # Two nominal five-minute cycles without a success start a new window.
        if kind not in previous or not timedelta(0) < end - previous[kind] < timedelta(minutes=10):
            uninterrupted[kind] = end
        previous[kind] = end
        windows[poll_id] = uninterrupted[kind]
    continuous_leads = []
    first = {}
    for url, title, published, received, rss in main.execute("""
        SELECT e.canonical_url,v.title,v.published_at,v.retrieved_at,
               CASE WHEN json_valid(v.source_metadata_json) THEN
               json_extract(v.source_metadata_json,'$.transport')='google_news_rss_fallback' END
        FROM events e JOIN event_versions v ON e.id=v.event_id
        WHERE e.provider IN ('Market-Moving Statements','Breaking World News')
        AND v.authority='secondary_news' AND v.version=1 ORDER BY v.retrieved_at,v.id"""):
        first.setdefault(url, (title, parse_timestamp(published), parse_timestamp(received), rss))
    counts, leads, seen = Counter(), [], set()
    collector = {}
    preexisting = 0
    for kind, url, title, stamp, source, origin, category, poll_id in news.execute("""
        SELECT kind,url,title,received,source_time,time_basis,timing,poll_id
        FROM timing_review ORDER BY received, poll_id, kind"""):
        if url in seen:
            counts["repeat_url"] += 1
            continue
        seen.add(url)
        observed, published = parse_timestamp(stamp), parse_timestamp(source)
        collector[url] = (title, published, observed, origin == "rss_date" and category != "baseline")
        if origin == "rss_date" and published and starts.get(kind) and published <= starts[kind]:
            preexisting += 1
        local = first.get(url)
        if not local:
            counts["unmatched"] += 1
        elif local[0] != title:
            counts["changed_title"] += 1
        elif not local[3] or origin != "rss_date" or not published or not observed or not local[2] or not starts.get(kind):
            counts["unverified_time"] += 1
        elif local[1] != published:
            counts["changed_date"] += 1
        elif published > min(local[2], observed):
            counts["invalid_sequence"] += 1
        elif category == "baseline" or published <= starts[kind]:
            counts["baseline_or_preexisting"] += 1
        else:
            counts["comparable"] += 1
            leads.append((local[2] - observed).total_seconds()/60)
            if poll_id in windows and published > windows[poll_id]:
                continuous_leads.append(leads[-1])
            if purchase(title) or classify(title):
                counts["matched_language"] += 1
                deadline = published + timedelta(hours=6)
                if observed <= deadline < local[2]:
                    counts["collector_only_timely"] += 1
                if local[2] <= deadline < observed:
                    counts["main_only_timely"] += 1
    # A one-sided receipt is provisional. Neither feed owes a story by a fixed time.
    coverage = {}
    for kind, matcher in (("purchase", purchase), ("endorsement", classify)):
        start = starts.get(kind)
        if not start:
            continue
        totals = Counter(shared=0, main_only_so_far=0, collector_only_so_far=0, conflicting=0)

        def eligible(row):
            return (row and row[3] and row[1] and row[2] and
                    start < row[1] <= row[2] and matcher(row[0]))

        for url in first.keys() | collector.keys():
            left, right = first.get(url), collector.get(url)
            if not (eligible(left) or eligible(right)):
                continue
            if not left:
                totals["collector_only_so_far"] += 1
            elif not right:
                totals["main_only_so_far"] += 1
            elif left[:2] == right[:2] and eligible(left) and eligible(right):
                totals["shared"] += 1
            else:
                totals["conflicting"] += 1
        coverage[kind] = dict(totals)
    return dict(continuous_collector_samples=len(continuous_leads),
                continuous_collector_median_minutes=(
                    round(median(continuous_leads), 2) if continuous_leads else None),
                coverage=coverage, counts=dict(counts), preexisting_rss=preexisting,
                median_lead_minutes=round(median(leads), 2) if leads else None)


def audit(archive, ledger):
    def read(path):
        return closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True))
    with read(archive) as news, read(ledger) as main:
        news.execute("BEGIN")
        main.execute("BEGIN")
        return compare(news, main)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(audit(args.archive, Settings.from_env().database_path))
