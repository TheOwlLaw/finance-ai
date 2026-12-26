"""Retrospective single-feed proxy for company-specific export coverage."""
from bisect import bisect_right
from pathlib import Path
from time import sleep
from urllib.parse import urlencode

from analysis.chip_baseline import history, summarize
from analysis.chip_forward import score
from analysis.chip_policy import classify
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import NY, digest
from finance_ai.timeutils import parse_timestamp

ROOT = Path("research_runs/chip-news-history")
QUERY = dict(symbols="NVDA", start="2025-01-01T00:00:00Z", end="2026-12-21T23:59:59Z",
             limit=50, sort="asc", include_content="false")


def archive():
    ROOT.mkdir(parents=True, exist_ok=True)
    query = QUERY.copy()
    market = None
    seen, rows = set(), {}
    while True:
        key = digest(query)
        if key in seen:
            raise ValueError("Repeated cursor")
        seen.add(key)
        path = ROOT / (key + ".json")
        if not path.exists():
            if market is None:
                _, market = clients()
            sleep(.4)
            page = market._get("/v1beta1/news?" + urlencode(query))
            store(path, dict(news=[{k: row[k] for k in ("id", "headline", "created_at", "updated_at", "source")}
                                   for row in page["news"]], token=page.get("next_page_token")))
        data = load(path)
        for row in data["news"]:
            if rows.setdefault(row["id"], row) != row:
                raise ValueError("Inconsistent article revision")
        if not data["token"]:
            return list(rows.values())
        query["page_token"] = data["token"]
        if len(seen) % 50 == 0:
            print(len(rows), data["news"][-1]["created_at"], flush=True)


def events(rows, days, prices):
    candidates = []
    for row in rows:
        item = classify(row["headline"] + " - " + row["source"])
        if not item or "NVDA" not in item["symbols"]:
            continue
        stamp = max(parse_timestamp(row[k]) for k in ("created_at", "updated_at"))
        if stamp > parse_timestamp(QUERY["end"]):
            continue
        candidates.append((stamp, row["id"]))
    through = -1
    for stamp, article in sorted(candidates):
        date = stamp.astimezone(NY).date().isoformat()
        index = bisect_right(days, date)
        if index <= through:
            yield article, date, "overlap", None
            continue
        through = index + 4
        window = days[index:index+5]
        if len(window) < 5:
            yield article, date, "pending", None
            continue
        yield article, date, "measured", score(window, prices, 10)


if __name__ == "__main__":
    rows = archive()
    days, prices = history()
    print(len(rows), min(r["created_at"] for r in rows), sorted({r["source"] for r in rows}))
    results = []
    for article, date, status, outcome in events(rows, days, prices):
        print(article, date, status, {k: round(v*100, 3) for k, v in outcome["excess"].items()}
              if outcome else "")
        if outcome:
            results.append(outcome)
    if results:
        print(summarize(results))
