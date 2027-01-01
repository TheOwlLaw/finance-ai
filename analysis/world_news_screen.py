"""Independent RSS snapshot, scored at receipt before liquidity checks. No orders."""
from collections import Counter
from datetime import timedelta
import json
from pathlib import Path

from analysis.world_news_pairs import fresh
from finance_ai.config import Settings
from finance_ai.impact import DeterministicImpactEstimator
from finance_ai.mapping import DeterministicMapper
from finance_ai.providers.news import news_sources
from finance_ai.research import ConservativeEventClassifier, ResearchPolicy
from finance_ai.service import build_event
from finance_ai.timeutils import utc_now


def score(rows, anchor, mapper):
    classifier = ConservativeEventClassifier()
    estimator = DeterministicImpactEstimator()
    results = {}
    for row in sorted(rows, key=lambda r: r.retrieved_at):
        keys = fresh([row], anchor)
        if not keys or keys[0] in results:
            continue
        event = build_event(row, mapper)
        rules = mapper.matching_rules(row.title, row.summary)
        impact = estimator.estimate(event, rules)
        theses = classifier.classify(event, impact.score, row.retrieved_at, ResearchPolicy())
        results[keys[0]] = dict(mapped=bool(event.exposures),
                                directional=any(t.symbol for t in theses),
                                reasons=sorted({reason for t in theses for reason in t.gate_reasons}))
    return results


def report(rows):
    return dict(unique=len(rows), mapped=sum(r["mapped"] for r in rows),
                directional=sum(r["directional"] for r in rows),
                vetoes=Counter(reason for r in rows for reason in r["reasons"]))


def snapshot():
    adapter = news_sources(Settings.from_env().user_agent)[0]
    if adapter.name != "Breaking World News":
        raise ValueError("Unexpected provider")
    mapper = DeterministicMapper.from_json(Path("config/event_mappings.json"))
    anchor = utc_now()
    standard = adapter._fetch_rss_fallback(RuntimeError())
    adapter.query += " when:1h"
    hour = adapter._fetch_rss_fallback(RuntimeError())
    if utc_now() - anchor > timedelta(seconds=60):
        raise ValueError("Slow pair")
    a, b = (score(rows, anchor, mapper) for rows in (standard, hour))
    return dict(anchor=anchor.isoformat(), classifier=ConservativeEventClassifier.version,
                standard_only=report([a[k] for k in a.keys()-b.keys()]),
                hour_only=report([b[k] for k in b.keys()-a.keys()]),
                shared_standard_copy=report([a[k] for k in a.keys() & b.keys()]))


if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=2))
