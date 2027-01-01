"""Offline rotation sensitivity and optional read-only five-close ranking."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
from statistics import median

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, choose_target, digest, normalize_bars, simulate
from .timeutils import parse_timestamp


def rankings(days, bars, strategy):
    width = strategy['lookback'] + 1
    if len(days) < width + 4:
        raise ValueError('Need five complete ranking windows')
    for end in range(len(days)-4, len(days)+1):
        history = {s:[bars[s][day]['c'] for day in days[end-width:end]] for s in strategy['symbols']}
        target = choose_target(history, strategy)
        scores = {s:v[-1]/v[0]-1 for s,v in history.items()}
        scores['Cash'] = 0
        best = target or 'Cash'
        runner = max(sorted(set(scores)-{best}), key=scores.get)
        yield dict(day=days[end-1], target=best, runner=runner, lead=scores[best]-scores[runner], scores=scores)


def recent(strategy):
    settings = Settings.from_env()
    auth = settings.alpaca_api_key, settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    market = AlpacaMarketData(*auth, 'sip')
    cutoff = parse_timestamp(broker.clock()['timestamp']).astimezone(NY) - timedelta(minutes=16)
    start = (cutoff.date()-timedelta(days=400)).isoformat()
    calendar = broker.calendar(start, cutoff.date().isoformat())
    days = [r['date'] for r in calendar
            if datetime.fromisoformat(r['date']+'T'+r['close']).replace(tzinfo=NY) <= cutoff]
    dataset = {s:market.daily_bars(s,start,cutoff.isoformat()) for s in strategy['symbols']}
    _, bars = normalize_bars(dataset, strategy['symbols'], 'SPY')
    for row in rankings(days, bars, strategy):
        print(row['day'],row['target'],row['runner'],f"{row['lead']*100:.2f} pp")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recent',action='store_true')
    args = parser.parse_args()
    def read(path):
        return json.loads(Path(path).read_text(encoding='utf8'))
    audit = read('config/momentum_schedule_v1.json')
    plan = read('config/strategy_experiment_v1.json')
    trial = read('config/paper_trial_v1.json')
    strategy = trial['strategy']
    if digest(plan) != audit['base_hash'] or strategy not in plan['strategies']:
        raise ValueError('Plan mismatch')
    if args.recent:
        return recent(strategy)
    root = Path('research_runs/etf-regime-research-v1-sip')
    envelope = read(root/'dataset.json')
    if (envelope['plan_hash'] != digest(plan) or envelope['feed'] != 'sip'
            or envelope['adjustment'] != 'all' or digest(envelope['bars']) != envelope['dataset_hash']):
        raise ValueError('Unexpected input archive')
    days, bars = normalize_bars(envelope['bars'], plan['symbols'], plan['benchmark'])
    report = dict(audit=audit, dataset_hash=envelope['dataset_hash'], scenarios=[])
    for cost in (plan['one_way_cost_bps'],trial['cost_bps_each_fill'],plan['stress_one_way_cost_bps']):
        for period, bounds in plan['periods'].items():
            excess = [simulate(days,bars,strategy,*bounds,plan['benchmark'],plan['starting_cash'],
                               cost,offset=i)['excess_return'] for i in range(strategy['rebalance_sessions'])]
            report['scenarios'].append(dict(cost=cost, period=period, excess_by_offset=excess))
            print(cost,period,sum(x>0 for x in excess),*[round(100*x,2) for x in
                  (min(excess),median(excess),max(excess),excess[0])])
    path = root.parent / f'momentum-schedule-{digest(report)[:16]}.json'
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
