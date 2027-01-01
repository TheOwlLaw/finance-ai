"""Forward test of single-company public trading coverage and absolute excess moves."""
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from statistics import median
import sys
import re
import time

from .afternoon_breadth import load, store
from .config import Settings
from .insider_experiment import daily_prices
from .leadership_forward import stamp
from .official_watch import recent
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest, NY
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/official-attention-v1')
START = parse_timestamp('2026-12-17T18:00:00Z')
TICKERS = dict(Nvidia='NVDA',Palantir='PLTR',Oracle='ORCL',Apple='AAPL',Microsoft='MSFT',
               Amazon='AMZN',Tesla='TSLA',Meta='META',Alphabet='GOOGL',Broadcom='AVGO',
               AMD='AMD',Intel='INTC')
TICKERS['Home Depot'] = 'HD'

# Keep the source archive intact. A company name or a market nickname is
# not evidence that a headline describes the official's personal trades.
NON_PERSON = re.compile(
    r"\bTrump\s+(?:Media|Put|Jr\.?|Junior|Organization)\b|"
    r"\b(?:Eric|Melania|Ivanka|Barron)\s+Trump\b|"
    r"\bstock trades\s+(?:above|below|near|higher|lower|flat|around|under|over|"
    r"at\s+(?:a\s+)?(?:discount|premium|record|new|all.time|52.week))\b|"
    r"\bstock trades\s+at\s+[$\d]", re.I)


def context(row):
    headline = ' '.join(row.get('title', '').split()).rsplit(' - ', 1)[0]
    return 'Ambiguous attribution' if NON_PERSON.search(headline) else row.get('category')


def eligibility(row, now):
    try:
        published = parsedate_to_datetime(row['published'])
        seen = parse_timestamp(row['observed'])
        if not published.tzinfo or not seen or not published<=seen<=now:
            return 'Invalid timing'
    except (TypeError, ValueError, OverflowError, AttributeError):
        return 'Invalid timing'
    if context(row) == 'Ambiguous attribution':
        return 'Ambiguous attribution'
    if seen-published>timedelta(hours=6):
        return 'Late arrival'
    if published<START:
        return 'Before study'
    if now-published>timedelta(hours=6):
        return 'Expired'
    if len(row['mentions'])!=1 or row['mentions'][0] not in TICKERS:
        return 'Ambiguous or unsupported'
    return 'Eligible'


def measure(days, prices, symbol):
    if len(days)!=21 or days!=sorted(set(days)):
        raise ValueError('Need 21 ordered sessions')
    def move(s,d):
        bar = prices[s][d]
        return bar['c']/bar['o']-1
    gaps = [100*abs(move(symbol,d)-move('SPY',d)) for d in days]
    baseline = median(gaps[:-1])
    return dict(absolute_pp=gaps[-1],median_pp=baseline,above=gaps[-1]>baseline)


def results():
    rows = []
    for path in ROOT.glob('call-*.json'):
        call = load(path)
        recorded = parse_timestamp(call['recorded'])
        calendar = call['calendar']
        if (eligibility(call['story'],recorded)!='Eligible'
                or TICKERS[call['story']['mentions'][0]]!=call['symbol']
                or recorded+timedelta(minutes=15)>stamp(calendar[-1],'open')):
            raise ValueError('Invalid call')
        row = {'Ticker':call['symbol'],'Session':calendar[-1]['date'],'Status':'Pending'}
        dest = ROOT/('score-'+digest(call)+'.json')
        if dest.exists():
            outcome = load(dest)
            prices = {s:daily_prices(v) for s,v in outcome['raw'].items()}
            score = measure([r['date'] for r in calendar],prices,call['symbol'])
            if outcome['registration']!=digest(call) or outcome['result']!=score:
                raise ValueError('Invalid outcome')
            row.update({'Status':'Above median' if score['above'] else 'At or below median',
                        'Absolute gap (pp)':score['absolute_pp'],'Prior median (pp)':score['median_pp']})
        rows.append(row)
    return sorted(rows,key=lambda r:r['Session'],reverse=True)


def cycle():
    ROOT.mkdir(parents=True,exist_ok=True)
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    market = AlpacaMarketData(*auth,feed='sip')
    calls = [load(p) for p in ROOT.glob('call-*.json')]
    _, rows = recent()
    for row in sorted(rows,key=lambda r:(r['observed'],r['url'])):
        now = utc_now()
        if eligibility(row,now)!='Eligible':
            continue
        symbol = TICKERS[row['mentions'][0]]
        if any(c['symbol']==symbol and now-parse_timestamp(c['recorded'])<timedelta(days=7) for c in calls):
            continue
        day = now.astimezone(NY).date()
        calendar = broker.calendar((day-timedelta(days=55)).isoformat(),(day+timedelta(days=12)).isoformat())
        now = utc_now()
        if eligibility(row,now)!='Eligible':
            continue
        index = next(i for i,d in enumerate(calendar) if stamp(d,'open')>=now+timedelta(minutes=15))
        if index<20:
            raise ValueError('Insufficient calendar')
        call = dict(symbol=symbol,story=row,recorded=now.isoformat(),calendar=calendar[index-20:index+1])
        store(ROOT/('call-'+digest(row['url'])+'.json'),call)
        calls.append(call)
    for call in calls:
        dest = ROOT/('score-'+digest(call)+'.json')
        calendar = call['calendar']
        close = stamp(calendar[-1],'close')
        if dest.exists() or utc_now()<close+timedelta(minutes=16):
            continue
        days = [r['date'] for r in calendar]
        symbol = call['symbol']
        raw = market.daily_bars_batch([symbol,'SPY'],days[0],close.isoformat())
        result = measure(days,{s:daily_prices(v) for s,v in raw.items()},symbol)
        store(dest,dict(registration=digest(call),result=result,raw=raw))
    print(utc_now().isoformat(),len(rows),'stories',len(calls),'calls',flush=True)


if __name__=='__main__':
    if '--watch' not in sys.argv:
        cycle()
    else:
        while True:
            try:
                cycle()
            except Exception as exc:
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            time.sleep(300)
