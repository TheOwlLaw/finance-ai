"""Local research collector independent of broker and study scheduling."""
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import time

from .official_review import fetch, digest, QUERY

ROOT = Path('research_runs/official-review')
DB = ROOT / 'history.sqlite3'


def record(db, report):
    observed = report['observed']
    with db:
        db.execute('''CREATE TABLE IF NOT EXISTS stories(
            url TEXT PRIMARY KEY, first_seen TEXT, last_seen TEXT, original TEXT)''')
        db.execute('CREATE TABLE IF NOT EXISTS polls(observed TEXT PRIMARY KEY, scanned INTEGER)')
        for row in report['review']:
            db.execute('''INSERT INTO stories VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET
                original=CASE WHEN excluded.first_seen < first_seen THEN excluded.original ELSE original END,
                first_seen=min(first_seen,excluded.first_seen), last_seen=max(last_seen,excluded.last_seen)''',
                       (row['url'], observed, observed, json.dumps(row)))
        db.execute('INSERT OR IGNORE INTO polls VALUES(?,?)', (observed, report['scanned']))


def recent(path=DB):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        latest = db.execute('SELECT max(observed) FROM polls').fetchone()[0]
        rows = db.execute('SELECT first_seen, original FROM stories ORDER BY first_seen DESC,url LIMIT 100')
        return latest, [dict(json.loads(raw), observed=stamp) for stamp, raw in rows]


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as db:
        for path in ROOT.glob('*.json'):
            report = json.loads(path.read_text(encoding='utf8'))
            if digest(report) == path.stem and report['query'] == QUERY:
                record(db, report)
        while True:
            try:
                report = fetch()
                record(db, report)
                print(report['observed'], report['scanned'], len(report['review']), flush=True)
            except Exception as error:
                print(datetime.now(timezone.utc).isoformat(), type(error).__name__, flush=True)
            time.sleep(900)


if __name__ == '__main__':
    main()
