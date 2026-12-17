"""Read-only opening sensitivity for previously recorded headlines."""
from contextlib import closing
from datetime import timedelta
import json
from math import isfinite
from pathlib import Path
import sqlite3
import sys

from .config import Settings
from .headline_study import SECTORS, active_policies
from .leadership_forward import stamp
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .tagged_news import archive_path
from .timeutils import parse_timestamp, utc_now


def check(rows, opening, bars):
    prices = {}
    for symbol, series in bars.items():
        values = {}
        for bar in series:
            when = parse_timestamp(bar['t'])
            price = float(bar['o'])
            if not when or when in values or not isfinite(price) or price <= 0:
                raise ValueError('Invalid or duplicate minute')
            values[when] = price
        prices[symbol] = values

    def ratio(symbol, offset):
        series = prices.get(symbol, {})
        start = opening + timedelta(minutes=offset)
        end = opening + timedelta(hours=1)
        if start in series and end in series:
            return series[end] / series[start]

    result = []
    for row in rows:
        if row['session'] != opening.date().isoformat():
            continue
        if parse_timestamp(row['recorded']) + timedelta(minutes=15) > opening:
            raise ValueError('Late registration')
        symbol = row['symbol']
        sector = SECTORS.get(symbol)
        item = dict(symbol=symbol, cohort=row['cohort'], sector=sector)
        for offset in (0, 5):
            stock = ratio(symbol, offset)
            for control in filter(None, ('SPY', sector)):
                reference = ratio(control, offset)
                item[f'{offset}m_vs_{control}_pp'] = (
                    round(100*(stock*999/1001-reference), 3) if stock and reference else None)
        result.append(item)
    return result


def prior_mornings(auth, market, day):
    from datetime import date
    end = date.fromisoformat(day) - timedelta(days=1)
    sessions = AlpacaPaperBroker(*auth).calendar((end-timedelta(days=60)).isoformat(), end.isoformat())[-20:]
    if len(sessions) != 20 or any(d['date'] >= day for d in sessions):
        raise ValueError('Invalid prior sessions')
    prices = market.adjusted_minutes_batch(['FRVO', 'SPY'], stamp(sessions[0], 'open').isoformat(),
                                          (stamp(sessions[-1], 'open')+timedelta(hours=1)).isoformat())
    results = []
    for session in sessions:
        opening = stamp(session, 'open')
        row = dict(session=session['date'], symbol='FRVO', cohort='historical control',
                   recorded=(opening-timedelta(minutes=15)).isoformat())
        results.append(dict(day=session['date'], **check([row], opening, prices)[0]))
    return dict(raw=prices, results=results)


def main(day):
    settings = Settings.from_env()
    auth = settings.alpaca_api_key, settings.alpaca_secret_key
    calendar = AlpacaPaperBroker(*auth).calendar(day, day)
    if len(calendar) != 1 or calendar[0]['date'] != day:
        raise ValueError('Not a session')
    opening = stamp(calendar[0], 'open')
    if utc_now() < opening + timedelta(minutes=77):
        raise ValueError('Wait for delayed bars')
    policies = active_policies(json.loads(Path('config/issuer_headline_v2.json').read_bytes()))
    uri = archive_path(settings.database_path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute("""SELECT policy,article,symbol,cohort,session,recorded
            FROM headline_calls WHERE session=? ORDER BY article""", (day,)) if r['policy'] in policies]
    if not rows:
        raise ValueError('No assigned records')
    symbols = {r['symbol'] for r in rows}
    funds = {SECTORS[s] for s in symbols if s in SECTORS}
    market = AlpacaMarketData(*auth, feed='sip')
    bars = market.adjusted_minutes_batch(sorted(symbols | funds | {'SPY'}), opening.isoformat(),
                                        (opening+timedelta(hours=1)).isoformat())
    result = check(rows, opening, bars)
    report = dict(raw=bars, records=rows, exploratory=result, observed=utc_now().isoformat())
    if 'FRVO' in symbols:
        report['prior'] = prior_mornings(auth, market, day)
        for key in ('0m_vs_SPY_pp','5m_vs_SPY_pp'):
            values = [r[key] for r in report['prior']['results'] if r[key] is not None]
            actual = next(r[key] for r in result if r['symbol']=='FRVO')
            if actual is not None:
                print(key, len(values), 'valid prior sessions,', sum(v>=actual for v in values), 'at least as high')
    dest = Path('research_runs') / ('headline-hour-' + digest(report)[:16] + '.json')
    with dest.open('x') as stream:
        json.dump(report, stream, allow_nan=False)
    for row in result:
        print(row)
    print(dest)


if __name__ == '__main__':
    main(sys.argv[1])
