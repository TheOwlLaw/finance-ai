"""Compare historical open fills with fixed minutes inside the trial window."""
from datetime import datetime, timedelta
import json
import math
from pathlib import Path

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import NY, digest, normalize_bars, simulate
from .timeutils import parse_timestamp


def read(path):
    return Path(path).read_text(encoding='utf8')


def opens(day, rows):
    start = datetime.fromisoformat(day+'T09:30:00').replace(tzinfo=NY)
    result = {}
    for row in rows:
        stamp = parse_timestamp(row['t']).astimezone(NY)
        seconds = (stamp-start).total_seconds()
        value = float(row['o'])
        if seconds % 60 or not 0 <= seconds < 900 or not math.isfinite(value) or value <= 0:
            raise ValueError('Invalid opening minute')
        minute = int(seconds//60)
        if minute in result:
            raise ValueError('Repeated opening minute')
        result[minute] = value
    return result


def fetch(directory, market, symbol, day):
    path = directory / f'{symbol}-{day}.json'
    if not path.exists():
        start = datetime.fromisoformat(day+'T09:30:00').replace(tzinfo=NY)
        rows = market.minute_bars(symbol,start.isoformat(),(start+timedelta(minutes=14)).isoformat())
        payload = dict(day=day,symbol=symbol,feed=market.feed,rows=rows)
        with path.open('x') as stream:
            json.dump(dict(payload=payload,sha=digest(payload)),stream,allow_nan=False)
    saved = json.loads(read(path))
    payload = saved['payload']
    if digest(payload)!=saved['sha'] or (payload['day'],payload['symbol'],payload['feed'])!=(day,symbol,'sip'):
        raise ValueError('Invalid minute archive')
    return opens(day,payload['rows'])


def shift(bars, minutes, offset):
    updated = {s:dict(series) for s,series in bars.items()}
    missing = []
    for (s,day), values in minutes.items():
        if 0 not in values or offset not in values:
            missing.append([s,day])
            continue
        source = bars[s][day]
        updated[s][day] = dict(source,o=source['o']*(values[offset]/values[0]))
    return (None if missing else updated), missing


def run(period=None):
    plan = json.loads(read('config/momentum_entry_delay_v1.json'))
    trial = json.loads(read('config/paper_trial_v1.json'))
    base = json.loads(read('config/strategy_experiment_v1.json'))
    panel = json.loads(read('research_runs/etf-regime-research-v1-sip/dataset.json'))
    if (digest(base)!=plan['base_hash'] or panel['plan_hash']!=digest(base)
            or digest(panel['bars'])!=panel['dataset_hash'] or trial['strategy'] not in base['strategies']
            or (panel['feed'],panel['adjustment'])!=('sip','all')):
        raise ValueError('Unexpected study inputs')
    days,bars = normalize_bars(panel['bars'],base['symbols'],base['benchmark'])
    if period:
        plan = dict(plan,period=period,rule=plan['rule'].replace('2024 through Dec 11 2026','the selected period'))
    bounds = (['2018-01-01','2026-12-11'] if period=='continuous' else base['periods'][plan['period']])
    print(plan['period'],bounds,flush=True)
    def replay(data):
        return simulate(days,data,trial['strategy'],*bounds,trial['benchmark'],
                        trial['initial_cash_each_leg'],trial['cost_bps_each_fill'])
    original = replay(bars)
    keys = {(f['symbol'],f['fill_session']) for f in original['fills']}
    keys.add((trial['benchmark'],original['start']))
    directory = Path('research_runs') / plan['id']
    directory.mkdir(exist_ok=True)
    settings = Settings.from_env()
    market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,'sip')
    print('Required symbol-days',len(keys),flush=True)
    minutes = {(s,d):fetch(directory,market,s,d) for s,d in sorted(keys)}
    results = {}
    for offset in [0,*plan['minutes_after_open']]:
        data,missing = shift(bars,minutes,offset)
        if offset and missing:
            results[offset] = dict(missing=missing)
        else:
            result = replay(data) if offset else original
            if result['decisions'] != original['decisions']:
                raise ValueError('Timing change affected the signal')
            results[offset] = dict(strategy=result['performance']['total_return'],
                                   spy=result['benchmark_performance']['total_return'],
                                   excess=result['excess_return'],drawdown=result['performance']['max_drawdown'])
        print(offset,results[offset],flush=True)
        if period and 'missing' not in results[offset]:
            results[offset].update(yearly=result['yearly'],spy_drawdown=result['benchmark_performance']['max_drawdown'],
                                   sessions=result['sessions'],trades=len(result['fills']),
                                   curve=[[a['observed_at'],a['equity'],b['equity']] for a,b in
                                          zip(result['equity_curve'],result['benchmark_curve'])])
    report = dict(plan=plan,trial=digest(trial),daily=panel['dataset_hash'],results=results,
                  minute_hash=digest([[s,d,v] for (s,d),v in minutes.items()]))
    path = directory / f'result-{digest(report)[:16]}.json'
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path,flush=True)
    return report


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true')
    if parser.parse_args().full:
        for period in ('continuous','development','validation','historical_holdout'):
            run(period)
    else:
        run()


if __name__ == '__main__':
    main()
