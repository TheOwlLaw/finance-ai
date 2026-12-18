"""Compare the fixed challenger and momentum on matched staggered starts."""
import json
from pathlib import Path
from statistics import median

from .breadth_credit import read
from .cross_market import features, select_target
from .strategy_experiment import digest, normalize_bars, simulate


def panel(directory, symbols):
    calendar = read(directory/'calendar.json')
    if digest(calendar['rows']) != calendar['rows_hash']:
        raise ValueError('Invalid calendar hash')
    days = [row['date'] for row in calendar['rows']]
    data = {}
    for symbol in symbols:
        row = read(directory/'prices'/(symbol+'.json'))
        if ((row['symbol'], row['feed'], row['adjustment']) != (symbol, 'sip', 'all')
                or digest(row['bars']) != row['bars_hash']):
            raise ValueError('Unexpected price input for '+symbol)
        data[symbol] = row['bars']
    sessions, bars = normalize_bars(data, symbols, 'SPY')
    if sessions != days or any(sorted(series) != days for series in bars.values()):
        raise ValueError('Calendar mismatch')
    return days, bars, digest(data)


def rotation_stats(history, strategy):
    # Volume is diagnostic only. Use a constant to avoid exposing future bars.
    return {s: features(history[s][-127:], [1]*21) for s in strategy['symbols']}


def challenger(history, strategy):
    return select_target(strategy['symbols'], rotation_stats(history, strategy))


def liquidated(curve, invested, bps):
    values = [point['equity'] for point in curve]
    if invested:
        values[-1] *= 1-bps/10000
    peak = values[0]
    drawdown = 0
    for value in values:
        peak = max(peak, value)
        drawdown = min(drawdown, value/peak-1)
    return dict(net=values[-1]/values[0]-1, drawdown=drawdown)


def compare(days, bars, strategy, start, end, bps=10, *, selector=challenger):
    starts = [d for d in days if start <= d <= end][:21]
    if len(starts) != 21 or strategy['rebalance_sessions'] != 21:
        raise ValueError('Expected all 21 starts')
    rows = []
    for first in starts:
        args = (days, bars, strategy, first, end, 'SPY', 100, bps)
        base = simulate(*args)
        trial = simulate(*args, selector=selector)
        row = dict(start=first, end=base['end'], spy=liquidated(base['benchmark_curve'], True, bps))
        for key, result in [('momentum', base), ('challenger', trial)]:
            invested = result['final_holding'] is not None
            row[key] = liquidated(result['equity_curve'], invested, bps)
            row[key].update(fills=len(result['fills'])+int(invested), decisions=digest(result['decisions']))
        rows.append(row)
    return rows


def summary(rows):
    result = {}
    for key in ('challenger', 'momentum', 'spy'):
        result[key] = {field: round(100*median(r[key][field] for r in rows), 2)
                       for field in ('net','drawdown')}
    for key in ('momentum','spy'):
        differences = [r['challenger']['net']-r[key]['net'] for r in rows]
        result['vs_'+key] = dict(wins=sum(d>0 for d in differences), median_pp=round(100*median(differences),2))
    return result


def main():
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    strategy = read('config/paper_trial_v1.json')['strategy']
    shadow = read('config/cross_market_shadow_v1.json')
    if shadow['symbols'] != strategy['symbols']:
        raise ValueError('Unmatched universe')
    days, bars, inputs = panel(directory, strategy['symbols'])
    report = dict(strategy=strategy, shadow=shadow, inputs=inputs, cost_bps=10, periods={})
    for start, end in [('2017-01-01', days[-1]), ('2017-01-01','2023-12-31'), ('2024-01-01',days[-1])]:
        rows = compare(days, bars, strategy, start, end)
        report['periods'][start+'/'+end] = rows
        print(start, end, summary(rows))
    path = directory/('rotation-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
