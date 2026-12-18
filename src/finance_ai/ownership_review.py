"""Review Item 3 of assigned initial Schedule 13D filings without trading."""
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
from time import sleep
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .config import Settings
from .ownership_study import LINK, TITLE, POLICY
from .strategy_experiment import digest
from .tagged_news import archive_path
from .timeutils import utc_now

NS = '{http://www.sec.gov/edgar/schedule13D}'
ROOT = Path('research_runs/ownership-review')
LIMIT = 2000000


def identity(title, url):
    match, link = TITLE.fullmatch(title), LINK.fullmatch(url)
    if (not match or match[1] != '13D' or not link or int(match[2]) != int(link[1])
            or link[2] != link[3].replace('-', '')):
        raise ValueError('Invalid SEC subject or accession')
    return match[2], link[2], url.rsplit('/',1)[0] + '/primary_doc.xml'


def parse(raw, cik):
    if len(raw)>LIMIT or b'<!DOCTYPE' in raw.upper() or b'\x00' in raw:
        raise ValueError('Unsupported SEC XML')
    root = ElementTree.fromstring(raw)
    def one(tag):
        nodes = root.findall('.//' + NS + tag)
        if len(nodes)!=1 or not (nodes[0].text or '').strip():
            raise ValueError('Missing or ambiguous ' + tag)
        return ' '.join(nodes[0].text.split())
    if (root.tag != NS+'edgarSubmission' or one('submissionType')!='SCHEDULE 13D'
            or one('issuerCIK')!=cik or one('liveTestFlag')!='LIVE'):
        raise ValueError('Filing mismatch')
    source = one('fundsSource')
    label = 'Manual review'
    if re.search(r'\bby inheritance\b',source,re.I) and re.search(
            r'\bno consideration was paid\b',source,re.I):
        label = 'Inheritance language, exclude from purchases'
    return dict(event=datetime.strptime(one('dateOfEvent'),'%m/%d/%Y').date().isoformat(),
                reason=label,source=source,xml_hash=sha256(raw).hexdigest())


def cycle():
    cfg = Settings.from_env()
    uri = archive_path(cfg.database_path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("""SELECT title,url,symbol,recorded FROM stories JOIN headline_calls
            USING(article,version) WHERE source='SEC' AND policy=? AND cohort='SEC 13D'
            ORDER BY recorded DESC LIMIT 50""",(POLICY,)).fetchall()
    ROOT.mkdir(parents=True, exist_ok=True)
    for title,url,symbol,recorded in rows:
        try:
            cik, accession, xml = identity(title,url)
            path = ROOT/(accession+'.json')
            if path.exists():
                continue
            sleep(1)
            with urlopen(Request(xml,headers={'User-Agent':cfg.user_agent}),timeout=15) as response:
                raw = response.read(LIMIT+1)
            checked = utc_now().isoformat()
            result = parse(raw,cik)
            payload = dict(symbol=symbol,recorded=recorded,checked=checked,url=url,**result)
            with path.open('x') as stream:
                json.dump(dict(payload=payload,sha=digest(payload)),stream)
            print(symbol, checked, result['reason'], flush=True)
        except Exception as exc:
            print(symbol,type(exc).__name__,flush=True)
    print(utc_now().isoformat(),'checked',len(rows),flush=True)


def table(root):
    rows = []
    for path in (root/ROOT).glob('*.json'):
        record = json.loads(path.read_bytes())
        p = record['payload']
        link = LINK.fullmatch(p['url'])
        if digest(p)!=record['sha'] or not link or link[2]!=path.stem:
            raise ValueError('Unexpected review archive')
        rows.append({'Symbol':p['symbol'],'Event':p['event'],'Reviewed UTC':p['checked'],
                     'Assessment':p['reason'],'Item 3':p['source'],'SEC':p['url']})
    return sorted(rows,key=lambda r:r['Reviewed UTC'],reverse=True)[:20]


if __name__=='__main__':
    if '--watch' not in sys.argv:
        cycle()
    else:
        while True:
            try:
                cycle()
            except Exception as exc:
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(900)
