"""Explain the latest shortlist using only its archived filings and quotes."""
import re

from .form4_intake import ROOT as INTAKE, LINK, screen
from .form4_liquidity import inspect
from .form4_notes import context, review
from .form4_screen import ROOT, assess, load


def owners(ids):
    known = set()
    missing = 0
    for raw in ids:
        if not re.fullmatch(r'[0-9]{1,10}', raw or '') or not int(raw):
            missing += 1
        else:
            known.add(int(raw))
    return len(known), missing


def reason(point, symbol):
    spy, stock = point['SPY'], point[symbol]
    if not inspect(spy, spy)[1]:
        return 'SPY failed'
    spread, valid = inspect(stock, spy)
    if spread is None:
        return 'No valid quote'
    if spread > 15:
        return 'Wide spread'
    return 'Passed' if valid else 'Time mismatch'


def explain(root, snapshot, *, fetch=False):
    rows = []
    for row in snapshot['rows']:
        symbol = row['Symbol']
        ids = []
        remaining = []
        labels = set()
        issuers = set()
        for key, checked in snapshot['picks'][symbol].items():
            if not re.fullmatch('[0-9]{18}', key):
                raise ValueError('Bad accession')
            item = load(root/INTAKE/(key+'.json'))
            link = LINK.fullmatch(item['url'])
            if (not link or link[2] != key or item['checked'] != checked or
                    item['result']['symbol'] != symbol or not screen(item['result'], item['published'])):
                raise ValueError('Different disclosure')
            issuers.add(int(link[1]))
            ids.append(owner_id(root, key, item, fetch))
            label = context(review(root, {'SEC': item['url'], 'Symbol': symbol}))
            labels.add(label)
            if label not in ('Employee plan mentioned', 'Financing mentioned', 'Pending review'):
                remaining.append(ids[-1])
        if len(issuers) != 1 or len(ids) != row['Filings']:
            raise ValueError('Different issuer or count')
        count, missing = owners(ids)
        detail = dict(Symbol=symbol, Buyers=count, **{'Unknown IDs': missing,
                      'Unflagged buyers': owners(remaining)[0], 'Purchase notes': ', '.join(sorted(labels))})
        if row['Passes'] is not None:
            data = load(root/ROOT/snapshot['session']/(symbol+'.json'))
            if any(row[k] != v for k,v in assess(symbol, **data).items()):
                raise ValueError('Different screen')
            checks = [reason(day[k], symbol) for day in data['days'].values()
                      for k in ('Entry','Exit')]
            for label in ('Passed','Wide spread','No valid quote','Time mismatch','SPY failed'):
                detail[label] = checks.count(label)
        rows.append(detail)
    return rows

def owner_id(root, key, item, fetch=False):
    result = item['result']
    if 'owner' in result:
        return result['owner']
    path = root/INTAKE/'owners'/(key+'.json')
    if fetch and not path.exists():
        from time import sleep
        from urllib.request import Request, urlopen
        from .form4_intake import Settings, LIMIT, parse, utc_now
        from .afternoon_breadth import store
        link = LINK.fullmatch(item['url'])
        if not link or link[2] != key:
            raise ValueError('Invalid filing link')
        request = Request(item['url'].split('-index.')[0]+'.txt',
                          headers={'User-Agent': Settings.from_env().user_agent})
        sleep(1)
        with urlopen(request, timeout=12) as response:
            parsed = parse(response.read(LIMIT+1), link[1])
        owner = parsed.pop('owner')
        if parsed != result:
            raise ValueError('Original filing changed')
        path.parent.mkdir(exist_ok=True)
        store(path, dict(owner=owner, document=result['document'], recovered=utc_now().isoformat()))
    if path.exists():
        cached = load(path)
        if cached['document'] != result['document']:
            raise ValueError('Different owner evidence')
        return cached['owner']


if __name__ == '__main__':
    from pathlib import Path
    for entry in explain(Path('.'), load(ROOT/'latest.json'), fetch=True):
        print(entry)
