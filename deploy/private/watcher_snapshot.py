"""Supplement a verified forward snapshot with standalone research collector state."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from forward_snapshot import REGISTERED, digest, readonly, safe, verify as verify_forward

DB = 'research_runs/official-review/history.sqlite3'
SUPPLEMENT = 'research_runs/official-review/purchase-context.sqlite3'


def databases(root):
    yield DB
    if (root/SUPPLEMENT).exists() or (root/SUPPLEMENT).is_symlink():
        yield SUPPLEMENT

MANIFEST = 'watcher-manifest.json'
DAY = r'\d{4}-\d{2}-\d{2}'
RULES = {'afternoon-breadth-v1': DAY+r'(?:\.score)?',
         'official-attention-v1': r'(?:call|score)-[0-9a-f]{64}',
         'headline-quotes':DAY, 'headline-close':DAY, 'noon-checks':DAY,
         'closing-checks':DAY, 'ownership-review':r'[0-9]{18}',
         'headline-review':DAY+r'-[0-9a-f]{16}',
         'array-quote-review':r'(?:latest|entry|exit)'}


def files(root):
    for folder,pattern in RULES.items():
        directory = root/'research_runs'/folder
        if not directory.is_dir():
            raise ValueError('Missing collector directory '+folder)
        for p in sorted(directory.glob('*.json')):
            if not re.fullmatch(pattern,p.stem):
                raise ValueError('Unexpected collector filename')
            yield p.relative_to(root).as_posix()


def inspect(root):
    verify_forward(root)
    hashes = {}
    for name in databases(root):
        with readonly(safe(root,name)) as db:
            if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):
                raise ValueError('Invalid collector history')
            totals = [db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('stories','polls')]
            if name == DB:
                counts = totals
        hashes[name] = hashlib.sha256(safe(root,name).read_bytes()).hexdigest()
    def payload(name):
        data = json.loads(safe(root,name).read_bytes())
        if digest(data['payload'])!=data['sha']:
            raise ValueError('Invalid collector checksum')
        return data['payload']
    calls, scores = set(),set()
    for name in files(root):
        value = payload(name)
        hashes[name] = digest(value)
        path = Path(name)
        folder = path.parent.name
        if folder=='afternoon-breadth-v1':
            day = path.stem.split('.')[0]
            if path.stem.endswith('.score'):
                call = payload(name.replace('.score.json','.json'))
                if value['registration']!=digest(call):
                    raise ValueError('Afternoon score mismatch')
            elif value['day']!=day:
                raise ValueError('Afternoon date mismatch')
        elif folder=='official-attention-v1':
            if path.stem.startswith('call-'):
                if path.stem!='call-'+digest(value['story']['url']):
                    raise ValueError('Attention URL mismatch')
                calls.add(digest(value))
            else:
                if path.stem!='score-'+value['registration']:
                    raise ValueError('Attention score name mismatch')
                scores.add(value['registration'])
        elif folder=='headline-close':
            if value['source']!=digest(payload(name.replace('headline-close','headline-quotes'))):
                raise ValueError('Opening check mismatch')
        elif folder=='headline-quotes':
            if value['day']!=path.stem:
                raise ValueError('Headline date mismatch')
        elif folder in ('noon-checks','closing-checks'):
            if value['result']['forecast']!=digest(payload(name.replace(folder,'cross-market-shadow-v1'))):
                raise ValueError('Replay forecast mismatch')
            at_noon = value['result']['end'][11:19]=='12:00:00'
            if at_noon != (folder=='noon-checks'):
                raise ValueError('Replay endpoint mismatch')
        elif folder=='ownership-review':
            link = re.fullmatch(r'https://www[.]sec[.]gov/Archives/edgar/data/[0-9]+/([0-9]{18})/([0-9]{10}-[0-9]{2}-[0-9]{6})-index[.]html?',value['url'])
            if not link or link[1]!=path.stem or link[2].replace('-','')!=path.stem:
                raise ValueError('Ownership accession mismatch')
        elif folder=='headline-review':
            if path.stem!=value['day']+'-'+digest(value['rows'])[:16]:
                raise ValueError('Headline review mismatch')
        elif folder=='array-quote-review':
            pin = REGISTERED['research_runs/array-ownership-v1']
            if path.stem=='latest':
                if value['bars']['registration']!=pin:
                    raise ValueError('Array forecast mismatch')
                for key in ('entry','exit'):
                    if key in value['quotes']:
                        point = payload(name.replace('latest.json',key+'.json'))
                        if value['quotes'][key]!=point['point']:
                            raise ValueError('Array quote mismatch')
            elif value['registration']!=pin:
                raise ValueError('Array point mismatch')
    if not scores.issubset(calls):
        raise ValueError('Orphan attention score')
    return dict(counts=counts,hashes=hashes)


def prepare(root,out):
    verify_forward(out)
    if (out/MANIFEST).exists():
        raise ValueError('Use a new rehearsal')
    for folder in (*RULES,'official-review'):
        (out/'research_runs'/folder).mkdir()
    for name in databases(root):
        with readonly(safe(root,name)) as source, closing(sqlite3.connect(out/name)) as target:
            source.backup(target)
    for name in files(root):
        with (out/name).open('xb') as stream:
            stream.write(safe(root,name).read_bytes())
    with (out/MANIFEST).open('x') as stream:
        json.dump(inspect(out),stream,sort_keys=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('--add-from',type=Path)
    args = parser.parse_args()
    if args.add_from:
        prepare(args.add_from,args.snapshot)
    result = inspect(args.snapshot)
    if json.loads(safe(args.snapshot,MANIFEST).read_bytes())!=result:
        raise ValueError('Collector archive differs from manifest')
    print(len(result['hashes']),'files verified, stories and polls',result['counts'])
