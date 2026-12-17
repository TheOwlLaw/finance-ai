"""Read-only delayed SIP replay for assigned headline records."""
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import re
import sqlite3
import sys
from uuid import uuid4

from .config import Settings
from .headline_study import active_policies
from .inventory_quotes import boundary, MissingQuote
from .leadership_forward import stamp
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .tagged_news import archive_path
from .timeutils import parse_timestamp, utc_now


def replay(market, symbol, opening, limits):
    if market.feed != 'sip' or not re.fullmatch('[A-Z]{1,5}',symbol) or symbol == 'SPY':
        raise ValueError('Unexpected feed or ticker')
    points, failures = {}, {}
    for label, seconds in [('Entry',300),('Recheck',305),('Exit',3600)]:
        try:
            points[label] = boundary(market,opening+timedelta(seconds=seconds),limits,(symbol,'SPY'))
        except MissingQuote as exc:
            failures[label] = str(exc)
    gap = None
    if not failures:
        def gross(s):
            return points['Exit'][s]['bid']/points['Recheck'][s]['ask']
        gap = 100*(gross(symbol)-gross('SPY'))
    return dict(points=points, failures=failures, gap=gap)


def table(root):
    rows = []
    for path in sorted((root/'research_runs/headline-quotes').glob('*.json'),reverse=True)[:20]:
        report = json.loads(path.read_bytes())
        if digest(report['payload']) != report['sha']:
            raise ValueError('Invalid quote archive')
        data = report['payload']
        for row in data['rows']:
            check = data['checks'][row['symbol']]
            rows.append({'Session':data['day'],'Symbol':row['symbol'],'Group':row['cohort'],
                         'Quote checks':', '.join(k+' '+v for k,v in check['failures'].items()) or 'Passed',
                         'Excess vs SPY (pp)':None if check['gap'] is None else round(check['gap'],3)})
    return rows


def main(day):
    settings = Settings.from_env()
    auth = settings.alpaca_api_key, settings.alpaca_secret_key
    calendar = AlpacaPaperBroker(*auth).calendar(day,day)
    if len(calendar)!=1 or calendar[0]['date']!=day:
        raise ValueError('Invalid session')
    opening = stamp(calendar[0],'open')
    if utc_now()<opening+timedelta(minutes=76):
        raise ValueError('Wait for delayed quotes')
    policies = active_policies(json.loads(Path('config/issuer_headline_v2.json').read_bytes()))
    uri = archive_path(settings.database_path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute("""SELECT policy,article,symbol,cohort,recorded
            FROM headline_calls WHERE session=? ORDER BY article""",(day,)) if r['policy'] in policies]
    if not rows or any(parse_timestamp(r['recorded'])+timedelta(minutes=15)>opening for r in rows):
        raise ValueError('Missing or late assignments')
    plan = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    limits = dict(max_age_seconds=plan['max_quote_age_seconds'],
                  max_spread_bps=plan['max_spread_bps'],max_skew_seconds=5)
    market = AlpacaMarketData(*auth,feed='sip')
    checks = {}
    for symbol in sorted({r['symbol'] for r in rows}):
        result = checks[symbol] = replay(market,symbol,opening,limits)
        print(symbol,result['failures'],result['gap'],flush=True)
    payload = dict(day=day,opening=opening.isoformat(),rows=rows,limits=limits,checks=checks)
    path = Path('research_runs/headline-quotes')/(day+'.json')
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        previous = json.loads(path.read_bytes())
        if previous != dict(payload=payload,sha=digest(payload)):
            raise ValueError('Archive differs from replay')
        return
    temp = path.with_suffix('.'+uuid4().hex+'.tmp')
    with temp.open('x') as stream:
        json.dump(dict(payload=payload,sha=digest(payload)),stream,allow_nan=False)
    temp.rename(path)


if __name__ == '__main__':
    main(sys.argv[1])
