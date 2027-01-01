"""Forward-only SEC ownership cohorts for the headline study."""
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import re
import sqlite3

from .strategy_experiment import digest
from .timeutils import parse_timestamp

TITLE = re.compile(r'SCHEDULE (13D|13G) - .+ \(([0-9]{10})\) \(Subject\)')
LINK = re.compile(r'https://www\.sec\.gov/Archives/edgar/data/([0-9]+)/([0-9]{18})/([0-9]{10}-[0-9]{2}-[0-9]{6})-index\.html?')
POLICY = digest(['ownership-v1', TITLE.pattern, LINK.pattern, 360, 15, 10])


def symbols(data):
    by_cik, by_symbol = {}, {}
    for row in data.values():
        cik, symbol = int(row['cik_str']), row['ticker']
        by_cik.setdefault(cik, set()).add(symbol)
        by_symbol.setdefault(symbol, set()).add(cik)
    return {cik: s for cik, names in by_cik.items() if len(names) == 1
            for s in names if len(by_symbol[s]) == 1 and re.fullmatch('[A-Z]{1,5}', s)}


def capture_ownership(db, database, clock):
    path = Path(database).with_name('ownership_tickers.json')
    if not path.exists():
        return None
    db.execute('CREATE TABLE IF NOT EXISTS ownership_cursor(policy TEXT PRIMARY KEY,last_id INTEGER,started TEXT)')
    cursor = db.execute('SELECT last_id,started FROM ownership_cursor WHERE policy=?', (POLICY,)).fetchone()
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro', uri=True)) as src:
        src.execute('BEGIN')
        last = src.execute('SELECT coalesce(max(id),0) FROM event_versions').fetchone()[0]
        if cursor is None:
            db.execute('INSERT INTO ownership_cursor VALUES (?,?,?)', (POLICY,last,clock().isoformat()))
            return 0
        if last < cursor[0]:
            raise ValueError('ownership event archive moved backwards')
        rows = src.execute("""SELECT v.title,e.canonical_url,v.retrieved_at,v.published_at
            FROM event_versions v JOIN events e ON e.id=v.event_id
            WHERE v.id>? AND v.version=1 AND e.provider='SEC' AND v.authority='primary_official'
              AND v.title LIKE 'SCHEDULE 13% (Subject)'
              AND NOT EXISTS (SELECT 1 FROM events old JOIN event_versions prior ON old.id=prior.event_id
                              WHERE old.canonical_url=e.canonical_url AND prior.id<v.id)
            ORDER BY v.id""", (cursor[0],)).fetchall()
    count = 0
    mapping = symbols(json.loads(path.read_bytes())) if rows else {}
    for title,url,stamp,publication in rows:
        match, link = TITLE.fullmatch(title), LINK.fullmatch(url or '')
        if not match or not link or link[2] != link[3].replace('-', '') or int(match[2]) != int(link[1]):
            continue
        symbol = mapping.get(int(match[2]))
        observed, published, now = parse_timestamp(stamp), parse_timestamp(publication), clock()
        if not (symbol and observed and published and parse_timestamp(cursor[1]) < observed <= now
                and published <= observed and now-published <= timedelta(hours=6)):
            continue
        article = 'ownership-' + link[3]
        version = digest([title,url,stamp,publication,symbol])
        db.execute("""INSERT OR IGNORE INTO stories
            (article,version,observed,created,source,symbols,title,url,timely,updated)
            VALUES (?,?,?,?,?,?,?,?,?,NULL)""",
            (article,version,stamp,publication,'SEC',symbol,title,url,int(observed-published<=timedelta(minutes=15))))
        count += db.execute("""INSERT OR IGNORE INTO headline_calls
            (policy,article,version,symbol,observed,recorded,cohort) VALUES (?,?,?,?,?,?,?)""",
            (POLICY,article,version,symbol,stamp,now.isoformat(),'SEC '+match[1])).rowcount
    db.execute('UPDATE ownership_cursor SET last_id=? WHERE policy=?', (last,POLICY))
    return count
