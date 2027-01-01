"""Explain the event pilot's selection gates without drafting orders."""
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import timedelta
import re
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .config import Settings
from .research import surprise_evidence
from .timeutils import parse_timestamp


def summarize(rows, categories, threshold):
    counts = Counter(dict.fromkeys(('assessments','category','potential_confidence',
                                    'passed_initial_gates','directional','eligible_score'),0))
    providers = {}
    blockers = Counter()
    all_flags = Counter()
    instant = 0
    timing = []
    instant_flags = Counter()
    top = 0.
    for row in rows:
        counts['assessments'] += 1
        if row['category'] not in categories:
            continue
        counts['category'] += 1
        reasons = json.loads(row['gate_reasons_json'])
        text = (row['title']+'\n'+row['summary']).lower()
        surprise = any(term in text for term in ('emergency','immediately','unexpected','surprise'))
        if 'classifier_version' in row.keys() and row['classifier_version'] in ('conservative-rules-v9', 'conservative-rules-v10','conservative-rules-v11'):
            surprise = surprise_evidence(text)
        # Preserve historical scoring when comparing classifier versions.
        potential = min(.82,.38+row['score']/400+(.08 if surprise else .03))
        top = max(top,potential)
        published = parse_timestamp(row['published_at'] or row['provider_time'])
        received = parse_timestamp(row['retrieved_at'])
        restored_pass = False
        if published and received and received>=published:
            penalty = min(20.,(received-published).total_seconds()/180)
            restored = min(100.,round(row['score']+penalty,2))
            restored_pass = min(.82,.38+restored/400+(.08 if surprise else .03))>=threshold
            instant += int(restored_pass)
            if restored_pass and potential < threshold and 'first_seen' in row.keys():
                first = parse_timestamp(row['first_seen'])
                if first and published <= first <= received:
                    early_penalty = min(20.,(first-published).total_seconds()/180)
                    early_score = min(100.,round(row['score']+penalty-early_penalty,2))
                    timing.append(dict(event=row['event_id'],provider=row['provider'],
                                       published=published.isoformat(),first=first.isoformat(),
                                       before_minutes=round((first-published).total_seconds()/60,1),
                                       later_minutes=round((received-first).total_seconds()/60,1),
                                       meets_at_first=min(.82,.38+early_score/400+(.08 if surprise else .03))>=threshold))
        flags = set()
        for reason in reasons:
            if reason.startswith("publication timestamp"):
                flags.add("timestamp")
            elif reason.startswith("event is stale"):
                flags.add('stale')
            elif 'liquidity snapshot' in reason or 'quote is stale' in reason or 'spread exceeds' in reason:
                flags.add('quotes')
            elif reason.startswith('novelty'):
                flags.add('novelty')
            elif reason.startswith('event is not confirmed'):
                flags.add('confirmation')
            elif reason == 'direction remains ambiguous':
                flags.add('direction')
            else:
                flags.add('other')
        source = row["provider"] if "provider" in row.keys() else "Unknown"
        stats = providers.setdefault(source, dict.fromkeys(
            ("assessed", "late", "missing_time", "timely", "confirmed", "novel",
             "initial_pass", "directional", "eligible"), 0))
        stats["assessed"] += 1
        missing_time = not published or not received or "timestamp" in flags
        stats["missing_time"] += int(missing_time)
        stats["late"] += int(not missing_time and "stale" in flags)
        timely = not missing_time and "stale" not in flags
        confirmed = timely and "confirmation" not in flags
        novel = confirmed and "novelty" not in flags
        initial = novel and not (flags - {"direction"})
        directional = initial and row["label"] in ("LONG_CANDIDATE", "SHORT_CANDIDATE")
        stats["timely"] += int(timely)
        stats["confirmed"] += int(confirmed)
        stats["novel"] += int(novel)
        stats["initial_pass"] += int(initial)
        stats["directional"] += int(directional)
        stats["eligible"] += int(directional and row["confidence"] >= threshold)
        all_flags.update(flags)
        if restored_pass:
            instant_flags.update(flags)
        if potential < threshold:
            continue
        counts['potential_confidence'] += 1
        blockers.update(flags)
        if flags - {'direction'}:
            continue
        counts['passed_initial_gates'] += 1
        if row['label'] in ('LONG_CANDIDATE','SHORT_CANDIDATE'):
            counts['directional'] += 1
            counts['eligible_score'] += int(row['confidence']>=threshold)
    return dict(providers=providers,timing=timing,counts=dict(counts), blockers=dict(blockers), highest_potential=top,
                threshold=threshold, no_delay_estimate=instant, original_flags_when_restored=dict(instant_flags), category_flags=dict(all_flags))


def arrival_audit(rows, categories, polls):
    """Count completed provider polls within the original freshness window."""
    starts = defaultdict(list)
    for poll in polls:
        start, end = map(parse_timestamp, (poll["started_at"], poll["completed_at"]))
        if start and end and start <= end:
            starts[poll["provider"]].append((start, end))
    for runs in starts.values():
        runs.sort()
    result = {}
    for row in rows:
        if row["category"] not in categories:
            continue
        reasons = json.loads(row["gate_reasons_json"])
        stale = next((r for r in reasons if r.startswith("event is stale")), None)
        if not stale:
            continue
        source = row["provider"]
        totals = result.setdefault(source, dict.fromkeys(
            ("late", "early_receipt", "prior_poll", "no_poll", "before_history", "unknown", "rss"), 0))
        totals["late"] += 1
        totals["rss"] += int(row["transport"] == "google_news_rss_fallback")
        first = parse_timestamp(row["first_seen"])
        publication = parse_timestamp(row["published_at"] or row["provider_time"])
        limit = re.search(r"limit ([0-9.]+)s", stale)
        if not limit or not publication or not first or first < publication:
            totals["unknown"] += 1
            continue
        deadline = publication + timedelta(seconds=float(limit[1]))
        if first <= deadline:
            totals["early_receipt"] += 1
            continue
        runs = starts[source]
        if runs and deadline < runs[0][0]:
            totals["before_history"] += 1
            continue
        i = bisect_left(runs, (publication,))
        j = bisect_left(runs, (deadline,))
        polled = any(end <= deadline for _, end in runs[i:j])
        totals["prior_poll" if polled else "no_poll"] += 1
    return result


def audit(path, categories, threshold):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        rows = db.execute("""SELECT e.id AS event_id,e.provider,first.retrieved_at AS first_seen,CASE WHEN json_valid(first.source_metadata_json) THEN json_extract(first.source_metadata_json,'$.transport') END AS transport,t.classifier_version,t.category,t.gate_reasons_json,t.confidence,t.label,
                             v.title,v.summary,i.score,v.published_at,v.provider_time,v.retrieved_at FROM research_theses t
                             JOIN events e ON e.id=t.event_id AND e.latest_version=t.event_version
                             JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                             JOIN event_versions first ON first.event_id=e.id AND first.version=1
                             JOIN impact_estimates i ON i.event_id=e.id
                             WHERE t.classifier_version IN ('conservative-rules-v5','conservative-rules-v6','conservative-rules-v7','conservative-rules-v8','conservative-rules-v9','conservative-rules-v10','conservative-rules-v11')""")
        rows = rows.fetchall()
        result = summarize(rows,categories,threshold)
        polls = db.execute("""SELECT provider,started_at,completed_at FROM ingestion_runs
                              WHERE status='ok' AND completed_at IS NOT NULL""")
        result["arrival"] = arrival_audit(rows, categories, polls)
        for item in result['timing']:
            # A completed successful poll is evidence of polling, not article availability.
            item['polls'] = db.execute("""SELECT COUNT(*) FROM ingestion_runs
                WHERE provider=? AND status='ok' AND julianday(started_at)>=julianday(?)
                AND julianday(completed_at)<julianday(?)""",
                (item['provider'],item['published'],item['first'])).fetchone()[0]
        return result


if __name__ == '__main__':
    settings = Settings.from_env()
    print(json.dumps(audit(settings.database_path,settings.auto_categories,settings.auto_min_confidence)))
