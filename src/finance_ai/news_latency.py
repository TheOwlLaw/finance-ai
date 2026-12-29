"""Read-only ticker-news latency audit using local worker receipts."""
from collections import Counter
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3

from .tagged_news import archive_path
from .timeutils import parse_timestamp


def polls(root, *, nonempty=False):
    receipts = {}
    logs = root/'logs'
    for path in (*logs.glob('goal-paper-*.log'), *logs.glob('serve-*.log')):
        with path.open('rb') as stream:
            for line in stream:
                if b'"tagged_news"' not in line:
                    continue
                try:
                    row = json.loads(line)['tagged_news']
                    if nonempty and row.get("seen",0) <= 0:
                        continue
                    stamp = parse_timestamp(row['observed'])
                    if stamp and row['status']=='ok':
                        receipts[stamp] = row.get('pages',1),row['new']
                except (ValueError,KeyError,TypeError,AttributeError):
                    continue
    return receipts


def summarize(receipts, stories):
    previous = {}
    last = None
    for stamp in sorted(receipts):
        previous[stamp] = last
        last = stamp
    counts = Counter(t for t,_ in stories)
    groups = {k:dict(total=0,timely=0,late=0,invalid=0,inside_gap=0)
              for k in ('Within 15 minutes','Over 15 minutes','Unmatched or initial')}
    threshold = timedelta(minutes=15)
    for observed,created in stories:
        prior = previous.get(observed)
        group = 'Unmatched or initial'
        if prior and receipts[observed]==(1,counts[observed]):
            group = 'Over 15 minutes' if observed-prior>threshold else 'Within 15 minutes'
        row = groups[group]
        row['total'] += 1
        if not created or not observed or created>observed:
            row['invalid'] += 1
        elif observed-created<=threshold:
            row['timely'] += 1
        else:
            row['late'] += 1
            if group=='Over 15 minutes' and prior<created:
                row['inside_gap'] += 1
    return groups


def audit(root,database):
    path = archive_path(database)
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows = db.execute("""SELECT observed,created FROM stories WHERE rowid IN
            (SELECT min(rowid) FROM stories WHERE article!='' AND article NOT GLOB '*[^0-9]*'
             GROUP BY article)""")
        stories = [(parse_timestamp(t),parse_timestamp(c)) for t,c in rows]
    return summarize(polls(root),stories)


if __name__=='__main__':
    print(json.dumps(audit(Path.cwd(),Path('data/rapid_events.sqlite3')),indent=2))
