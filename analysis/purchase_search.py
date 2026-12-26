"""Compare secondary purchase searches. Never backdate a receipt or register a call."""
from datetime import timedelta
from pathlib import Path

from analysis.forecast_watch import publish
from finance_ai.config import Settings
from finance_ai.official_statements import purchase, reports
from finance_ai.providers.news import GdeltNewsAdapter, StatementNewsAdapter
from finance_ai.timeutils import utc_now

QUERIES = {
    "general": StatementNewsAdapter.purchases.removesuffix(" sourcelang:english"),
    "focused": 'site:marketbeat.com ("Rep." OR "Sen.") ("Shares" OR "Stock Purchase")',
}


def candidates(rows, archived, anchor):
    found = {}
    for row in rows:
        match = purchase(row.title)
        if not match or not row.published_at or not anchor-timedelta(days=7) <= row.published_at <= anchor:
            continue
        title = " ".join(row.title.split())
        if title in found:
            continue
        found[title] = dict(symbol=match["symbol"], title=title, url=row.canonical_url,
                            published=row.published_at.isoformat(), received=row.retrieved_at.isoformat(),
                            fresh=timedelta() <= row.retrieved_at-row.published_at <= timedelta(hours=6),
                            archived=title in archived)
    return found


def run():
    old = {" ".join(r["headline"].split()) for r in reports(Settings.from_env().database_path, purchase)}
    anchor = utc_now()
    results = {}
    for label, query in QUERIES.items():
        adapter = GdeltNewsAdapter("Research", query+" when:7d", "FinanceAI/1.0")
        rows = adapter._fetch_rss_fallback(RuntimeError())
        hits = candidates(rows, old, anchor)
        results[label] = dict(query=adapter.query, returned=len(rows), hits=hits)
    for label, other in (("focused","general"), ("general","focused")):
        hits = results[label]["hits"]
        extra = [r for t,r in hits.items() if t not in results[other]["hits"] and not r["archived"]]
        print(label, results[label]["returned"], len(hits), "unique additions",
              [(r["symbol"], r["published"], r["fresh"]) for r in extra])
    path = Path("research_runs/purchase-search") / anchor.strftime("%Y%m%dT%H%M%S%fZ.json")
    publish(path, dict(anchor=anchor.isoformat(), searches=results))


if __name__ == "__main__":
    run()
