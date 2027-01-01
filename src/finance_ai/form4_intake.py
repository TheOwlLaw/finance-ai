"""Read-only first-look Form 4 purchase screen. No market orders."""
from collections import deque
from contextlib import closing
from uuid import uuid4
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from .config import Settings
from .ownership_study import LINK
from .providers.sec_insiders import number
from .strategy_experiment import digest, NY
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/form4-intake')
LIMIT = 2000000


def transaction_day(value):
    """Keep the reported calendar day for XML dates with optional timezone."""
    match = re.fullmatch(
        r'([0-9]{4}-[0-9]{2}-[0-9]{2})(?:Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))?',
        value or '')
    if not match:
        raise ValueError('Invalid Form 4 transaction date')
    return date.fromisoformat(match[1]).isoformat()


def holding_change(root, purchases):
    """Infer only the disclosed ownership line, never total personal wealth."""
    txs = root.findall('nonDerivativeTable/nonDerivativeTransaction')
    if len(txs) != 1 or len(purchases) != 1:
        return None
    tx = txs[0]
    kind = tx.findtext('ownershipNature/directOrIndirectOwnership/value')
    balance = tx.find('postTransactionAmounts/sharesOwnedFollowingTransaction')
    if kind not in ('D', 'I') or balance is None or balance.find('.//footnoteId') is not None:
        return None
    try:
        after = number(balance.findtext('value', ''))
        before = after - number(purchases[0]['shares'])
        if before < 0:
            return None
        growth = str(round(100 * (after - before) / before, 2)) if before else None
    except (ValueError, ArithmeticError):
        return None
    role = root.find('reportingOwner/reportingOwnerRelationship')
    return dict(before=str(before), after=str(after), increase_pct=growth, direct=kind == 'D',
                officer_title=role.findtext('officerTitle', '').strip() if role is not None else '',
                director=role is not None and role.findtext('isDirector', '').lower() in ('1', 'true'))


def parse(raw, cik):
    if len(raw)>LIMIT or b'\x00' in raw:
        raise ValueError('Unsupported document')
    docs = re.findall(rb'<ownershipDocument\b.*?</ownershipDocument>',raw,re.S)
    if len(docs)!=1 or raw.count(b'<ownershipDocument') != 1:
        raise ValueError('Expected one ownership document')
    # A separate EX-24 power of attorney can contain an HTML declaration.
    # Only the ownership XML is parsed. Reject declarations elsewhere.
    if b'<!DOCTYPE' in raw.upper():
        prefix, tail = raw.split(docs[0], 1)
        exhibit = re.compile(
            rb'\s*</XML>\s*</TEXT>\s*</DOCUMENT>\s*<DOCUMENT>\s*<TYPE>EX-24\s+'
            rb'<SEQUENCE>\d+\s+<FILENAME>[A-Za-z0-9_.-]+\.html?\s+<TEXT>\s*'
            rb'<!DOCTYPE html PUBLIC "-//IETF//DTD HTML//EN">\s*<html>', re.I)
        if (b'<!DOCTYPE' in (prefix + docs[0]).upper() or tail.upper().count(b'<!DOCTYPE') != 1
                or not exhibit.match(tail)):
            raise ValueError('Unsupported document')
    root = ET.fromstring(docs[0])
    if root.findtext('documentType')!='4' or int(root.findtext('issuer/issuerCik'))!=int(cik):
        raise ValueError('Issuer or form mismatch')
    symbol = root.findtext('issuer/issuerTradingSymbol','').strip().upper()
    owners = root.findall('reportingOwner')
    amounts = []
    unpriced = []
    sales = False
    for tx in root.findall('nonDerivativeTable/nonDerivativeTransaction'):
        code = tx.findtext('transactionCoding/transactionCode')
        if code=='S':
            sales = True
        if code!='P' or tx.findtext('transactionAmounts/transactionAcquiredDisposedCode/value')!='A':
            continue
        qty = number(tx.findtext('transactionAmounts/transactionShares/value',''))
        field = tx.find('transactionAmounts/transactionPricePerShare')
        if field is not None and field.find('value') is None and qty>0:
            refs = [node.get('id') for node in field.findall('footnoteId')]
            notes = {n.get('id') for n in root.findall('footnotes/footnote') if (n.text or '').strip()}
            if refs and all(ref and ref in notes for ref in refs):
                unpriced.append(dict(day=transaction_day(tx.findtext('transactionDate/value')),
                                     shares=str(qty),price_refs=refs,
                                     ownership=tx.findtext('ownershipNature/directOrIndirectOwnership/value','')))
                continue
        price = number(tx.findtext('transactionAmounts/transactionPricePerShare/value',''))
        if min(qty,price)<=0:
            raise ValueError('Nonpositive purchase')
        amounts.append(dict(day=transaction_day(tx.findtext('transactionDate/value')),
                            shares=str(qty),price=str(price),
                            direct=tx.findtext('ownershipNature/directOrIndirectOwnership/value')=='D',
                            security=tx.findtext('securityTitle/value','')))
    insider = len(owners)==1 and any(owners[0].findtext('reportingOwnerRelationship/'+k,'').lower()
                                    in ('true','1') for k in ('isDirector','isOfficer'))
    result = dict(symbol=symbol, owner=owners[0].findtext('reportingOwnerId/rptOwnerCik') if insider else None,
                purchases=amounts, sales=sales, insider=insider,
                plan=root.findtext('aff10b5One','').lower() in ('1','true'),
                document=sha256(raw).hexdigest())
    if unpriced:
        result['unpriced_purchases'] = unpriced
    elif insider and amounts:
        change = holding_change(root, amounts)
        if change:
            result['holding_change'] = change
    return result


def screen(result, publication):
    stamp = parse_timestamp(publication).astimezone(NY).date()
    return direct_value(result, lambda day: stamp-timedelta(days=3) <= day <= stamp)


def exclusion(result):
    if result.get('unpriced_purchases'):
        return 'No numeric price in transaction field'
    if not result['insider']:
        return 'No director or officer identified'
    if result['sales']:
        return 'Sale in same filing'
    if result['plan']:
        return 'Trading plan indicated'
    if not re.fullmatch('[A-Z]{1,5}',result['symbol']) or result['symbol'] in ('NONE','NULL','NA'):
        return 'Unsupported ticker'
    return None


def direct_value(result, eligible_date):
    if exclusion(result):
        return Decimal(0)
    return sum((number(t['price'])*number(t['shares']) for t in result['purchases']
                if t['direct'] and re.search(r'\bcommon (stock|shares?)\b',t['security'],re.I)
                and eligible_date(date.fromisoformat(t['day']))),Decimal(0))


def schedule(pending, retries, now):
    ready = deque(k for k in pending if k not in retries or
                  parse_timestamp(retries[k]['after'])<=now)
    for i in range(len(ready)):
        yield ready.pop() if i%4==3 else ready.popleft()


def coverage(root):
    path = root/ROOT/'coverage.state'
    return json.loads(path.read_bytes()) if path.exists() else None


def defer(retries, key, reason, now):
    attempts = min(5,retries.get(key,{}).get('attempts',0)+1)
    retries[key] = dict(reason=reason,attempts=attempts,
                        after=(now+timedelta(minutes=10*2**(attempts-1))).isoformat())


def collect(limit=40):
    cfg = Settings.from_env()
    ROOT.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(cfg.database_path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows = db.execute("""SELECT v.title,e.canonical_url,v.published_at,v.retrieved_at
            FROM events e JOIN event_versions v ON e.id=v.event_id
            WHERE e.provider='SEC' AND v.authority='primary_official' AND v.version=1
            AND v.title LIKE '4 - % (Issuer)' AND v.published_at>=?
            ORDER BY v.retrieved_at DESC""",((utc_now()-timedelta(hours=24)).isoformat(),)).fetchall()
    pending = {}
    seen_ids = set()
    invalid = 0
    now = utc_now()
    for title,url,pub,seen in rows:
        link = LINK.fullmatch(url)
        m = re.search(r'\(([0-9]{10})\) \(Issuer\)$',title)
        if not m or not link or int(m[1])!=int(link[1]) or link[2]!=link[3].replace('-',''):
            invalid += 1
            continue
        key = link[2]
        if not parse_timestamp(pub)<=parse_timestamp(seen)<=now:
            invalid += 1
            continue
        seen_ids.add(key)
        if not (ROOT/(key+'.json')).exists():
            pending[key] = (url,pub,seen,m[1])
    old = coverage(Path('.')) or {}
    retries = {k:v for k,v in old.get('retries',{}).items() if k in pending}
    count = failures = 0
    pause = 300
    for key in schedule(pending,retries,now):
        if count>=limit:
            break
        url,pub,seen,cik = pending[key]
        path = ROOT/(key+'.json')
        count += 1
        sleep(1)
        try:
            with urlopen(Request(url.split('-index.')[0]+'.txt',headers={'User-Agent':cfg.user_agent}),timeout=12) as f:
                raw = f.read(LIMIT+1)
            failures = 0
            result = parse(raw,cik)
            value = screen(result,pub)
            item = dict(result=result,url=url,published=pub,seen=seen,checked=utc_now().isoformat(),value=str(value))
            if value:
                from .form4_notes import extract
                try:
                    item['notes'] = extract(raw, cik, result['document'])
                except (KeyError, ValueError, ET.ParseError):
                    print('Unresolved notes', key, flush=True)
            temp = path.with_suffix('.'+uuid4().hex+'.tmp')
            with temp.open('x') as f:
                json.dump(dict(payload=item,sha=digest(item)),f)
            temp.rename(path)
            pending.pop(key)
            retries.pop(key,None)
            if result['purchases']:
                print(result['symbol'],value,key,flush=True)
        except (URLError,TimeoutError,ConnectionError) as exc:
            code = getattr(exc,'code',None)
            defer(retries,key,str(code or type(exc).__name__),utc_now())
            failures += 1
            if code in (403,429) or failures >= 3:
                pause = 900
                break
        except (ValueError,TypeError,ET.ParseError) as exc:
            defer(retries,key,type(exc).__name__,utc_now())
    state = dict(checked=utc_now().isoformat(), eligible=len(seen_ids), invalid=invalid,
                 pending=len(pending), retries=retries, attempted=count,
                 oldest=min((r[1] for r in pending.values()),default=None))
    temp = ROOT/(uuid4().hex+'.tmp')
    temp.write_text(json.dumps(state))
    temp.replace(ROOT/'coverage.state')
    print(state['checked'],'attempted',count,'pending',len(pending),'errors',len(retries),flush=True)
    return 60 if count==limit and pause==300 else pause


def report(root, *, include_exclusions=False):
    excluded = []
    rows = []
    delays = []
    total = 0
    for path in (root/ROOT).glob('*.json'):
        record = json.loads(path.read_bytes())
        item = record['payload']
        link = LINK.fullmatch(item['url'])
        value = screen(item['result'],item['published'])
        if (record['sha']!=digest(item) or not link or link[2]!=path.stem
                or link[3].replace('-','')!=path.stem or number(item['value'])!=value):
            raise ValueError('Invalid Form 4 review')
        published,seen,checked = (parse_timestamp(item[k]) for k in ('published','seen','checked'))
        if not published<=seen<=checked:
            raise ValueError('Unexpected filing timestamps')
        delays.append((seen-published).total_seconds())
        total += bool(item['result']['purchases'] or item['result'].get('unpriced_purchases'))
        if include_exclusions and not value and (item['result']['purchases'] or item['result'].get('unpriced_purchases')):
            unpriced = item['result'].get('unpriced_purchases', [])
            supplement = root/ROOT/'ownership' / path.name
            if unpriced and supplement.exists():
                from .afternoon_breadth import load
                verified = load(supplement)
                original = [{k:v for k,v in tx.items() if k!='ownership'} for tx in unpriced]
                if (verified['document']!=item['result']['document'] or
                        [{k:v for k,v in tx.items() if k!='ownership'} for tx in verified['rows']]!=original):
                    raise ValueError('Mismatched ownership supplement')
                unpriced = verified['rows']
            ownership = {'I':'Indirect', 'D':'Direct'}
            excluded.append({'Symbol':item['result']['symbol'],
                             'Unpriced ownership':', '.join(sorted({
                                 ownership.get(tx.get('ownership'),'Unconfirmed') for tx in unpriced})),
                             'Price field references':', '.join(sorted({
                                 ref for tx in unpriced for ref in tx['price_refs']})),
                             'First exclusion':exclusion(item['result']) or 'No qualifying recent direct common purchase',
                             'Published UTC':item['published'],'SEC':item['url']})
        if value:
            rows.append({'Symbol':item['result']['symbol'],'Reported value':float(value),
                         'Holding increase (%)':item['result'].get('holding_change', {}).get('increase_pct'),
                         'Published UTC':item['published'],'Screened UTC':item['checked'],
                         'Screen delay (s)':round((checked-published).total_seconds(),1),
                         'Feed delay (s)':round(delays[-1],1),'SEC':item['url']})
    summary = sorted(delays),total,sorted(rows,key=lambda r:r['Screened UTC'],reverse=True)
    if include_exclusions:
        return (*summary, sorted(excluded,key=lambda r:r['Published UTC'],reverse=True))
    return summary


if __name__=='__main__':
    if '--watch' in sys.argv:
        while True:
            try:
                pause = collect(40)
            except Exception as exc:
                pause = 300
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(pause)
    else:
        collect(int(sys.argv[1]) if len(sys.argv)>1 else 40)
