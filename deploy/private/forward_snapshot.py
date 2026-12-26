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
REGISTERED = {
    'research_runs/sector-volume-forward-v1': 'ef137470156600d326d5d69225b6906dbdfeb91a7f776853e90821f6374f0a82',
    'research_runs/dollar-forward-v1': '8f2597932b9f038f77cf6a869566ca1d207774c83c50598a1c6cf4fbb3c048f6',
    'research_runs/leadership-mix-forward-v1': 'aff4c09a3860d7699951b4440e1ebe4b8c425b961cbaf1af4cee5efa0cef2bd2',
    'research_runs/array-ownership-v1': '0c148cad4747c283220e09e60ca93d0644e794539bb9528e11e894e6a72246ec',
}
FOLDERS = (MARKET, OPTIONS, INVENTORY, QUOTES, *REGISTERED)
MANIFEST = 'forward-manifest.json'
SCORING = {
    'research_runs/trio-forward': r'\d{4}-\d{2}-\d{2}\.json',
    'research_runs/forecast-outcomes': r'(fxi|targets|lag)\.json',
    'research_runs/late-targets-v1': r'\d{4}-\d{2}-\d{2}\.(call|score)\.json',
    'research_runs/late-target-sector': r'\d{4}-\d{2}-\d{2}\.json',
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def files(root):
    for folder, pattern in SCORING.items():
        for path in sorted((root/folder).glob("*.json")):
            if not re.fullmatch(pattern, path.name):
                raise ValueError("Unexpected scoring filename")
            yield path.relative_to(root).as_posix()
    for folder in FOLDERS:
        directory = root / folder
        if not directory.is_dir():
            raise ValueError('Missing forward research directory')
        if folder in REGISTERED:
            if not (directory/'registration.json').is_file():
                raise ValueError('Missing forward registration')
            yield folder+'/registration.json'
        for path in sorted(directory.glob('*.json')):
            if folder in REGISTERED and path.name=='registration.json':
                continue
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
    calendars = {}
    forward_prices = 0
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
        folder = Path(name).parent.as_posix()
        if folder in SCORING:
            if digest(record["payload"]) != record["sha"]:
                raise ValueError("Invalid scoring archive")
            continue
        if folder in REGISTERED:
            expected = REGISTERED[folder]
            if Path(name).name=='registration.json':
                if record['sha']!=expected or digest(record['payload'])!=expected:
                    raise ValueError('Unexpected forward registration')
                calendars[folder] = {row['date'] for row in record['payload']['calendar']}
            else:
                if (day not in calendars[folder] or record['registration']!=expected
                        or record['sha']!=digest(record['raw'])):
                    raise ValueError('Unmatched forward prices')
                forward_prices += 1
        elif name.startswith(INVENTORY + '/') and not name.endswith('.score.json'):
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
    return dict(registrations=len(calendars), forward_prices=forward_prices,
                stories=stories, headline_calls=calls, forecasts=len(forecasts),
                inventory=len(releases), inventory_scores=inventory_scores, paired_quotes=paired_quotes,
                options=options, scores=scores, hashes=hashes)


def prepare(root, output):
    names = list(files(root))
    output.mkdir(mode=0o700)
    for folder in ('data', *FOLDERS, *SCORING):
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
