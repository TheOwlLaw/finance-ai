"""Rehearse and verify the private forward-research portion of a host handoff."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

NEWS = 'data/rapid_events.sqlite3.news.sqlite3'
MARKET = 'research_runs/cross-market-shadow-v1'
OPTIONS = 'research_runs/indicative-skew-v1'
INVENTORY = 'research_runs/eia-inventory-v1'
QUOTES = 'research_runs/eia-paired-quotes-v1'
FOLDERS = (MARKET, OPTIONS, INVENTORY, QUOTES)
MANIFEST = 'forward-manifest.json'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def files(root):
    for folder in FOLDERS:
        directory = root / folder
        if not directory.is_dir():
            raise ValueError('Missing forward research directory')
        for path in sorted(directory.glob('*.json')):
            pattern = r'\d{4}-\d{2}-\d{2}' + (r'(\.score)?' if folder in (MARKET, INVENTORY) else '') + r'\.json'
            if not re.fullmatch(pattern, path.name):
                raise ValueError('Unexpected archive filename')
            yield path.relative_to(root).as_posix()


def safe(root, name):
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('File outside snapshot')
    return path


def readonly(path):
    return closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True))


def inspect(root):
    with readonly(safe(root, NEWS)) as db:
        db.execute('BEGIN')
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Damaged news database')
        if db.execute("""SELECT 1 FROM headline_calls h LEFT JOIN stories s
                         ON h.article=s.article AND h.version=s.version
                         WHERE s.article IS NULL LIMIT 1""").fetchone():
            raise ValueError('Headline forecast missing its story version')
        stories = db.execute('SELECT count(*) FROM stories').fetchone()[0]
        calls = db.execute('SELECT count(*) FROM headline_calls').fetchone()[0]
    hashes = {}
    forecasts = {}
    releases = {}
    calls_by_week = {}
    inventory_scores = paired_quotes = 0
    scores = options = 0
    for name in [NEWS, *files(root)]:
        raw = safe(root, name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        if name == NEWS:
            continue
        record = json.loads(raw)
        day = Path(name).name[:10]
        if name.startswith(INVENTORY + '/') and not name.endswith('.score.json'):
            data = record['data']
            if (digest(data) != record['sha'] or not data['observed']
                    or data['payload']['metadata']['time_period']['end_date'] != day):
                raise ValueError('Invalid inventory observation')
            releases[day] = record['sha']
        elif name.startswith((INVENTORY + '/', QUOTES + '/')):
            result = record['result']
            call = result['call']
            quote = name.startswith(QUOTES + '/')
            allowed = ('measured', 'outside_session', 'unavailable') if quote else ('measured', 'outside_session')
            if (digest(result) != record['sha'] or result['status'] not in allowed
                    or call['week'] != day or day not in releases or call['archive'] != releases[day]
                    or calls_by_week.setdefault(day, call) != call):
                raise ValueError('Unmatched inventory outcome')
            if quote:
                paired_quotes += 1
            else:
                inventory_scores += 1
        elif name.startswith(OPTIONS + '/'):
            data = record['data']
            if digest(data) != record['sha'] or data['forecast'] != forecasts[day]:
                raise ValueError('Unmatched option observation')
            options += 1
        elif name.endswith('.score.json'):
            if record['sha'] != forecasts[day] or record['result']['status'] != 'measured':
                raise ValueError('Unmatched score')
            scores += 1
        else:
            payload = record['payload']
            if digest(payload) != record['sha'] or payload['result']['day'] != day:
                raise ValueError('Invalid forecast')
            forecasts[day] = record['sha']
    if not forecasts:
        raise ValueError('Empty forecast archive')
    return dict(stories=stories, headline_calls=calls, forecasts=len(forecasts),
                inventory=len(releases), inventory_scores=inventory_scores, paired_quotes=paired_quotes,
                options=options, scores=scores, hashes=hashes)


def prepare(root, output):
    names = list(files(root))
    output.mkdir(mode=0o700)
    for folder in ('data', *FOLDERS):
        (output / folder).mkdir(parents=True)
    with readonly(safe(root, NEWS)) as source, closing(sqlite3.connect(output / NEWS)) as dest:
        source.backup(dest)
    for name in names:
        with (output / name).open('xb') as target:
            target.write(safe(root, name).read_bytes())
    report = inspect(output)
    if list(files(root)) != names or any(
            hashlib.sha256(safe(root, n).read_bytes()).hexdigest() != report['hashes'][n] for n in names):
        raise ValueError('Archive changed during rehearsal')
    with (output / MANIFEST).open('x', encoding='utf8') as stream:
        json.dump(report, stream, indent=2)
    return report


def verify(root):
    report = inspect(root)
    if report != json.loads(safe(root, MANIFEST).read_bytes()):
        raise ValueError('Snapshot differs from manifest')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--review-copy', type=Path)
    args = parser.parse_args()
    result = prepare(args.root, args.review_copy) if args.review_copy else verify(args.root)
    print(json.dumps({k: v for k, v in result.items() if k != 'hashes'}))
