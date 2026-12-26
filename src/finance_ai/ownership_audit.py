"""Read-only audit of initial SEC 13D filings and explicit open-market rows."""
from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
import re
import sqlite3
from time import sleep
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .config import Settings
from .ownership_review import LIMIT, NS, identity, parse
from .strategy_experiment import NY
from .timeutils import parse_timestamp

ROOT = Path('research_runs/ownership-xml')
ROW = re.compile(r'(\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})) Open market (purchase|sale) '
                 r'([1-9]\d{0,2}(?:,\d{3})*|[1-9]\d*) \$(\d+(?:\.\d+)?)(?= |$)', re.I)


def trades(text, published):
    """Count literal dated rows only. Never infer transaction size from holdings."""
    text = ' '.join(text.split())
    matches = list(ROW.finditer(text))
    if not matches or len(matches) != len(re.findall(r'\bopen market\b', text, re.I)):
        return None
    rows = []
    for m in matches:
        stamp, action, amount, price = m.groups()
        day = datetime.strptime(stamp, '%m/%d/%Y' if len(stamp.split('/')[-1])==4 else '%m/%d/%y').date()
        if day > published or Decimal(price)<=0:
            raise ValueError('Invalid trade')
        qty = int(amount.replace(',','')) * (1 if action.lower()=='purchase' else -1)
        rows.append((day, qty, Decimal(price)))
    if len(set(rows)) != len(rows):
        return None
    recent = [(q,p) for d,q,p in rows if published-timedelta(days=7)<d<=published]
    buys = sum(q for q,p in recent if q>0)
    cost = sum(q*p for q,p in recent if q>0)
    return dict(parsed=len(rows), last=max(d for d,q,p in rows).isoformat(),
                recent_buys=buys, recent_sales=-sum(q for q,p in recent if q<0),
                purchase_value=round(float(cost),2), average=round(float(cost/buys),4) if buys else None)


def main():
    cfg = Settings.from_env()
    ROOT.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(cfg.database_path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows = db.execute("""SELECT v.title,e.canonical_url,v.published_at,v.retrieved_at
            FROM events e JOIN event_versions v ON e.id=v.event_id
            WHERE e.provider='SEC' AND v.authority='primary_official' AND v.version=1
            AND v.title LIKE 'SCHEDULE 13D - % (Subject)' ORDER BY v.retrieved_at""").fetchall()
    seen = set()
    for title, url, publication, retrieval in rows:
        cik, accession, xml = identity(title,url)
        if accession in seen:
            continue
        seen.add(accession)
        path = ROOT/(accession+'.xml')
        if not path.exists():
            sleep(1)
            with urlopen(Request(xml,headers={'User-Agent':cfg.user_agent}),timeout=15) as response:
                raw = response.read(LIMIT+1)
            parse(raw,cik)
            with path.open('xb') as stream:
                stream.write(raw)
        raw = path.read_bytes()
        result = parse(raw,cik)
        root = ElementTree.fromstring(raw)
        published = parse_timestamp(publication)
        delay = (parse_timestamp(retrieval)-published).total_seconds()
        descriptions = root.findall('.//'+NS+'transactionDesc')
        detail = None
        if len(descriptions)==1 and result['reason']=='Manual review' and delay>=0:
            detail = trades(descriptions[0].text or '',published.astimezone(NY).date())
        print(accession,result['event'],round(delay,1),detail or result['reason'])


if __name__=='__main__':
    main()
