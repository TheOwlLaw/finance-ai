"""Replay recorded analyst calls at every minute of the paper entry window."""
from collections import defaultdict
from contextlib import closing
from datetime import timedelta
import json
import math
from pathlib import Path
import sqlite3
from statistics import mean

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.headline_study import SECTORS, archive_path, target_policy
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp, utc_now

WINDOW = range(5, 15)


def replay(rows, day, minutes, daily, *, sectors=False):
    opening = stamp(day, 'open')
    times = [opening + timedelta(minutes=i) for i in WINDOW]
    symbols = {row['symbol'] for row in rows}
    if not rows or len(symbols) != len(rows) or 'SPY' in symbols:
        raise ValueError('Expected distinct stock calls')
    prices = {}
    funds = {SECTORS[s] for s in symbols} if sectors else set()
    for symbol in symbols | {'SPY'} | funds:
        bars = minutes[symbol]
        if [parse_timestamp(b['t']) for b in bars] != times:
            raise ValueError('Incomplete or misaligned minute prices')
        prices[symbol] = [float(b['o']) for b in bars]
        if any(not math.isfinite(p) or p <= 0 for p in prices[symbol]):
            raise ValueError('Invalid entry price')
    scores = []
    for row in rows:
        ticker = row['symbol']
        if (row['session'] != day['date'] or parse_timestamp(row['closing']) != stamp(day,'close')
                or parse_timestamp(row['recorded']) + timedelta(minutes=15) > opening):
            raise ValueError('Ineligible receipt or session')
        archive = json.loads(row['evidence'])['bars']
        for s in (ticker, 'SPY'):
            if daily_prices(daily[s]) != {day['date']: archive[s]}:
                raise ValueError('Daily prices changed since original score')
        def gap(stock, index):
            return archive[ticker]['c']*.999/(stock*1.001) - archive['SPY']['c']/index
        if not math.isclose(gap(archive[ticker]['o'], archive['SPY']['o']), row['excess'], abs_tol=1e-10):
            raise ValueError('Original score mismatch')
        scores.append([100*gap(a,b) for a,b in zip(prices[ticker], prices['SPY'])])
    result = dict(session=day['date'], symbols=sorted(symbols),
                opening_pp=100*mean(r['excess'] for r in rows),
                window_pp=[mean(values) for values in zip(*scores)])


    if sectors:
        moves = {}
        for fund in funds | {'SPY'}:
            bars = daily_prices(daily[fund])
            if set(bars) != {day['date']}:
                raise ValueError('Mismatched sector session')
            bar = bars[day['date']]
            moves[fund] = [bar['c']/p for p in [bar['o'], *prices[fund]]]
        # Preserve one benchmark weight per stock even when holdings share a fund.
        differences = [100*mean(moves[SECTORS[s]][i]-spy for s in symbols)
                       for i, spy in enumerate(moves['SPY'])]
        result['sector_relative'] = dict(
            opening_pp=result['opening_pp']-differences[0],
            window_pp=[v-d for v,d in zip(result['window_pp'], differences[1:])])
    return result


def summarize(days):
    values = [d['window_pp'] for d in days]
    by_minute = [mean(v) for v in zip(*values)]
    return dict(days=len(days), opening_pp=mean(d['opening_pp'] for d in days),
                first_pp=by_minute[0], last_pp=by_minute[-1], average_pp=mean(by_minute),
                worst_fixed_minute_pp=min(by_minute), positive_days=sum(mean(v)>0 for v in values))


def run():
    plan = json.loads(Path('config/issuer_headline_v2.json').read_text(encoding='utf8'))
    path = archive_path(Settings.from_env().database_path)
    groups = defaultdict(list)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        for row in db.execute("""SELECT * FROM headline_calls WHERE policy=? AND session!='duplicate'
                                 ORDER BY session,symbol""", (target_policy(plan),)):
            groups[row['session'], row['cohort']].append(row)
    broker, market = clients()
    results = defaultdict(list)
    for (date, cohort), rows in groups.items():
        if any(r['excess'] is None for r in rows):
            print(date, cohort, 'pending or incomplete')
            continue
        day, = broker.calendar(date, date)
        if utc_now() < stamp(day,'close') + timedelta(minutes=16):
            raise ValueError('Session not yet measurable')
        names = {r['symbol'] for r in rows}
        symbols = sorted({'SPY'} | names | {SECTORS[s] for s in names})
        start = stamp(day,'open') + timedelta(minutes=5)
        minutes = market.adjusted_minutes_batch(symbols, start.isoformat(),
                                                (start+timedelta(minutes=10,seconds=-1)).isoformat())
        daily = market.daily_bars_batch(symbols,date,stamp(day,'close').isoformat())
        result = replay(rows, day, minutes, daily, sectors=True)
        results[cohort].append(result)
        print(date, cohort, result['symbols'], round(mean(result['window_pp']), 3),
              'vs sector', round(mean(result['sector_relative']['window_pp']), 3))
    for cohort, days in results.items():
        print(cohort, summarize(days))
        print(cohort, 'vs sector', summarize([d['sector_relative'] for d in days]))
    out = Path('research_runs/target-delay')
    out.mkdir(parents=True, exist_ok=True)
    (out/'results.json').write_text(json.dumps(dict(checked=utc_now().isoformat(), days=results),
                                                indent=2, allow_nan=False), encoding='utf8')


if __name__ == '__main__':
    run()
