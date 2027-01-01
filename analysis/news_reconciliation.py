"""Retrospective provider reconciliation. Never write to the live story archive."""
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from time import sleep
from urllib.parse import urlencode

from finance_ai.afternoon_breadth import load, store
from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.headline_study import target_change
from finance_ai.strategy_experiment import digest
from finance_ai.tagged_news import acceptable_url, archive_path, watchlist
from finance_ai.timeutils import parse_timestamp, utc_now


def fetch(market, symbols, start, end):
    params = dict(symbols=",".join(sorted(symbols)), start=start.isoformat(), end=end.isoformat(),
                  limit=50, sort="asc", include_content="false")
    tokens, rows = set(), {}
    for page in range(50):
        if page:
            sleep(.4)
        data = market._get("/v1beta1/news?" + urlencode(params))
        for r in data["news"]:
            item = [r[k] for k in ("headline","created_at","updated_at","symbols")]
            item.append(acceptable_url(r.get("url")))
            if not r["id"] or rows.setdefault(str(r["id"]),item) != item:
                raise ValueError("Missing ID or conflicting article")
        token = data.get("next_page_token")
        if not token:
            return rows
        if token in tokens:
            raise ValueError("Repeated news cursor")
        tokens.add(token)
        params["page_token"] = token
    raise ValueError("Incomplete archive")


def compare(rows, local, start, end, symbols, plan):
    counts, targets = Counter(), Counter()
    for article,(title,created,updated,tags,eligible_url) in rows.items():
        published, changed = parse_timestamp(created), parse_timestamp(updated)
        if not published or not changed or changed < published:
            counts["invalid_time"] += 1
            continue
        if not start <= published < end or changed >= end:
            counts["outside"] += 1
            continue
        watched = sorted(symbols.intersection(tags))
        if not watched:
            counts["unmapped"] += 1
            continue
        first = local.get(article)
        if not first and not eligible_url:
            label = "link_filtered"
        elif not first:
            label = "absent"
        elif first[0] is None:
            label = "conflict"
        elif first[0] >= end:
            label = "after_cutoff"
        elif first[1:] != (title.strip(),published,watched,changed) or first[0] < changed:
            label = "conflict"
        elif first[0]-published > timedelta(hours=6):
            label = "late"
        else:
            label = "within_6h"
        counts[label] += 1
        if (len(watched)==1 and watched[0] in plan["issuers"] and title.count("$")==2
                and target_change(plan,watched[0],title)=="up"):
            targets[label] += 1
    return dict(articles=dict(counts), numeric_increases=dict(targets))


def audit(day):
    start = datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc)
    end = start+timedelta(days=1)
    if end > utc_now():
        raise ValueError("Use a completed UTC date")
    root = Path.cwd()
    symbols = watchlist(root)
    plan = json.loads((root/"config/issuer_headline_v2.json").read_bytes())
    path = root/"research_runs/news-reconciliation-v2"/(str(day)+"-"+digest(sorted(symbols))[:12]+".json")
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        rows = fetch(clients()[1],symbols,start,end)
        store(path,dict(day=str(day),symbols=sorted(symbols),checked=utc_now().isoformat(),rows=rows))
    record = load(path)
    if record["symbols"] != sorted(symbols) or record["day"] != str(day):
        raise ValueError("Wrong archive")
    local = {}
    uri = archive_path(Settings.from_env().database_path).resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        for article,observed,title,created,tags,updated in db.execute(
                "SELECT article,observed,title,created,symbols,updated FROM stories ORDER BY rowid"):
            local.setdefault(article,(parse_timestamp(observed),title,parse_timestamp(created),tags.split(", "),parse_timestamp(updated)))
    return compare(record["rows"],local,start,end,symbols,plan)


if __name__ == "__main__":
    import sys
    for value in sys.argv[1:]:
        print(value,audit(date.fromisoformat(value)),flush=True)
