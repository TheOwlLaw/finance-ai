"""Compare quote feeds at fixed one-minute checkpoints after the paper window."""
from datetime import timedelta
from pathlib import Path
from statistics import median
import json

from .afternoon_breadth import load, store
from .form4_forward import clients
from .inventory_quotes import boundary, MissingQuote
from .open_comparison import ROOT, PLAN, PIN, calendar, point
from .opening_quotes import sample, quotes
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

SYMBOLS = ('DBC','SPY')


def compare(iex, sip, skew):
    if any(iex[s]['status'][0]!='ok' for s in SYMBOLS):
        return dict(status='IEX unavailable')
    if not sip:
        return dict(status='SIP unavailable')
    observations = {s:iex[s]['observations'][0] for s in SYMBOLS}
    times = [parse_timestamp(q[2]) for q in observations.values()]
    times.extend(parse_timestamp(sip[s]['time']) for s in SYMBOLS)
    if (max(times)-min(times)).total_seconds()>skew:
        return dict(status='Unsynchronized')
    gaps = {s:10000*(observations[s][1]/sip[s]['ask']-1) for s in SYMBOLS}
    return dict(status='Matched',relative=gaps['DBC']-gaps['SPY'],**gaps)


def run(lag):
    root = Path('.')
    day = calendar(root)[0]
    first = point(day)
    if utc_now()<first+timedelta(minutes=26):
        raise ValueError('Wait for delayed data')
    plan = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    if lag not in (0,5):
        raise ValueError('Expected initial or five-second check')
    first += timedelta(seconds=lag)
    path = ROOT/('feed-check.json' if not lag else 'feed-recheck.json')
    if not path.exists():
        from .config import Settings
        from .providers.alpaca_data import AlpacaMarketData
        cfg = Settings.from_env()
        iex = AlpacaMarketData(cfg.alpaca_api_key,cfg.alpaca_secret_key,'iex')
        _,sip = clients()
        data = []
        for minute in range(10):
            when = first+timedelta(minutes=minute)
            start = when-timedelta(seconds=plan['max_quote_age_seconds'])
            left = {s:sample(quotes(iex,s,start,when),[when],s,plan) for s in SYMBOLS}
            try:
                right = boundary(sip,when,PLAN['quotes'],SYMBOLS)
            except MissingQuote:
                right = None
            data.append(dict(when=when.isoformat(),iex=left,sip=right))
            print(minute,flush=True)
        store(path,dict(data=data,registration=PIN,plan=digest(plan)))
    record = load(path)
    if record['registration']!=PIN or record['plan']!=digest(plan) or len(record['data'])!=10:
        raise ValueError('Different study')
    entry = load(ROOT/(day['date']+'.json'))
    initial = record['data'][0]['sip']
    if entry['registration']!=PIN or (not lag and initial and 'quotes' in entry and
                                      any(entry['quotes'][s]!=initial[s] for s in SYMBOLS)):
        raise ValueError('Different opening quotes')
    rows = []
    for i, pair in enumerate(record['data']):
        if parse_timestamp(pair['when'])!=first+timedelta(minutes=i):
            raise ValueError('Incorrect sample time')
        result = compare(pair['iex'],pair['sip'],plan['max_mark_skew_seconds'])
        print(i,result)
        if result['status']=='Matched':
            rows.append(result)
    if rows:
        print('Median bp', {s:median(r[s] for r in rows) for s in (*SYMBOLS,'relative')})


if __name__=='__main__':
    run(0)
    run(5)
