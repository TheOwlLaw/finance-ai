"""Exploratory SEC listing notices. Gross midpoint returns only, no orders."""
import json
import re
from collections import defaultdict
from pathlib import Path

from analysis import delayed_news as n
from analysis.purchase_quotes import normalize, point_reason
from finance_ai.leadership_forward import NY, stamp
from finance_ai.storage import Database


def identify(title, summary, seen, mapping):
    if not re.search(r"\bItem 3\.01:", summary):
        return None
    match = re.fullmatch(r"8-K - .+ \((\d{10})\) \(Filer\)", title)
    names = mapping.get(int(match[1]), set()) if match else set()
    if len(names) != 1:
        return "ambiguous or unknown"
    date = seen.astimezone(NY).date().isoformat()
    if "<b>Filed:</b> " + date not in summary:
        return "filing date mismatch"
    return next(iter(names))


def window(days, seen):
    for day in days:
        entry = stamp(day, "open") + 30*n.MIN
        if entry >= seen + 15*n.MIN:
            return entry, stamp(day, "close") - 10*n.MIN


def score(name, times, quotes):
    ratios = []
    for when, raw in zip(times, quotes, strict=True):
        q = {s: normalize(raw.get(s)) for s in (name, "SPY")}
        reason = point_reason(q, name, when)
        if reason != "pass":
            return reason
        def total(s):
            return q[s]["ask"] + q[s]["bid"]
        ratios.append((total(name), total("SPY")))
    a, b = ratios
    return round(100*(b[0]/a[0] - b[1]/a[1]), 4)


def main():
    mapping = defaultdict(set)
    for row in json.loads(Path("data/ownership_tickers.json").read_bytes()).values():
        mapping[int(row["cik_str"])].add(row["ticker"])
    with Database(n.Settings.from_env().database_path).connect() as db:
        rows = db.execute("""SELECT v.title,v.summary,min(v.retrieved_at)
            FROM event_versions v JOIN events e ON e.id=v.event_id
            WHERE e.provider='SEC' AND v.title LIKE '8-K -%'
            GROUP BY v.event_id ORDER BY min(v.retrieved_at)""").fetchall()
    broker, market = n.clients()
    now = n.utc_now()
    days = broker.calendar(rows[0][2][:10], (now+10*1440*n.MIN).date().isoformat())
    used = set()
    for title, summary, receipt in rows:
        seen = n.parse_timestamp(receipt)
        name = identify(title, summary, seen, mapping)
        if not name:
            continue
        print(receipt[:10], name, end=" ")
        times = window(days, seen)
        if not name.isalpha() or not times or now < times[1]+16*n.MIN:
            print("excluded or pending")
            continue
        if (name, times) in used:
            print("duplicate")
            continue
        used.add((name, times))
        path = Path("research_runs/listing-v1") / (name+times[0].strftime("-%Y%m%d.json"))
        if not path.exists():
            n.publish(path, [n.latest(market, t, [name]) for t in times])
        print(times[0].date(), score(name, times, n.load(path)))


if __name__ == "__main__":
    main()
