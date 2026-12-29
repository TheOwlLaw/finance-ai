"""Compare secondary purchase searches. Never backdate a receipt or register a call."""
from datetime import timedelta
from pathlib import Path

from finance_ai.afternoon_breadth import load
from finance_ai.config import Settings
from finance_ai.official_statements import purchase, reports
from finance_ai.providers.news import GdeltNewsAdapter, StatementNewsAdapter
from finance_ai.timeutils import utc_now, parse_timestamp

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


def run(path=None):
    from analysis.forecast_watch import publish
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
    path = path or Path("research_runs/purchase-search") / anchor.strftime("%Y%m%dT%H%M%S%fZ.json")
    publish(path, dict(anchor=anchor.isoformat(), searches=results))


def hourly(root, now):
    if now >= parse_timestamp("2027-01-28T00:00Z"):
        return "ended"
    path = root/"research_runs/purchase-search"/now.strftime("hour-%Y%m%dT%HZ.json")
    if path.exists():
        load(path)
        return "recorded"
    run(path)
    return "captured"


def compare_first(samples, *, opportunities=False, as_of=None):
    """Same poll is a tie. Never count publisher time as receipt."""
    first = {}
    anchors = []
    for sample in sorted(samples, key=lambda s: parse_timestamp(s["anchor"])):
        anchor = parse_timestamp(sample["anchor"])
        anchors.append(anchor)
        for label, query in QUERIES.items():
            search = sample["searches"][label]
            if search["query"] != query+" when:7d":
                raise ValueError("Changed search")
            for title, hit in search["hits"].items():
                published = parse_timestamp(hit["published"])
                received = parse_timestamp(hit["received"])
                if not published <= anchor <= received or (as_of is not None and received>as_of):
                    raise ValueError("Invalid search timing")
                seen = first.setdefault((title,published), {})
                if label not in seen or received < seen[label][1]:
                    seen[label] = (anchor,received)
    counts = dict(total=len(first), late=0, same_poll=0, focused_first=0, general_first=0,
                  focused_only=0, general_only=0)
    timing = dict(backlog=0, no_poll=0, late_with_poll=0, timely=0)
    for (_,published), seen in first.items():
        label = min(seen, key=lambda k: seen[k][1])
        if seen[label][1]-published > timedelta(hours=6):
            counts["late"] += 1
            deadline = published + timedelta(hours=6)
            if deadline < anchors[0]:
                timing["backlog"] += 1
            elif any(published <= t <= deadline for t in anchors):
                timing["late_with_poll"] += 1
            else:
                timing["no_poll"] += 1
        elif len(seen)==1:
            counts[label+"_only"] += 1
        elif seen["focused"][0] == seen["general"][0]:
            counts["same_poll"] += 1
        else:
            counts[label+"_first"] += 1
    timing["timely"] = counts["total"] - counts["late"]
    if opportunities:
        return counts, timing
    return counts


def coverage(root, now):
    """Check archived UTC slots from the first paired poll through the last closed hour."""
    from datetime import datetime, timezone
    end = parse_timestamp("2027-01-28T00:00Z")
    now = now.astimezone(timezone.utc)
    closed = min(end, now.replace(minute=0, second=0, microsecond=0))
    slots = {}
    for path in sorted((root/"research_runs/purchase-search").glob("hour-*.json")):
        slot = datetime.strptime(path.name, "hour-%Y%m%dT%HZ.json").replace(tzinfo=timezone.utc)
        sample = load(path)
        anchor = parse_timestamp(sample["anchor"])
        if slot >= end or not slot <= anchor <= now or anchor >= slot+timedelta(hours=1, minutes=2):
            raise ValueError("Unexpected search slot")
        slots[slot] = sample
    if not slots:
        return None
    first = min(slots)
    elapsed = int((closed-first).total_seconds()//3600)
    missing = [first+timedelta(hours=i) for i in range(elapsed)
               if first+timedelta(hours=i) not in slots]
    # Count only the uninterrupted tail of archived slots, including the
    # current hour if it was already captured. Never erase an older gap.
    last = max(slots)
    restored = sum(t > missing[-1] for t in slots) if missing else len(slots)
    counts, timing = compare_first(slots.values(), opportunities=True, as_of=now)
    # Count publication times whose entire six-hour opportunity has elapsed.
    anchors = sorted(parse_timestamp(sample["anchor"]) for sample in slots.values())
    stop = min(now,end)
    horizon = timedelta(hours=6)
    mature = max(0,(stop-anchors[0]-horizon).total_seconds())
    blind = sum(max(0,(b-a-horizon).total_seconds()) for a,b in zip(anchors,anchors[1:]+[stop]))
    return dict(polls=len(slots), restored=restored, latest=parse_timestamp(slots[last]["anchor"]),
                missing=missing, counts=counts, timing=timing, blind_seconds=blind, mature_seconds=mature)


if __name__ == "__main__":
    import sys
    if "--summary" in sys.argv:
        paths = list(Path("research_runs/purchase-search").glob("hour-*.json"))
        print(len(paths), "paired polls", compare_first(load(p) for p in paths))
    else:
        run()
