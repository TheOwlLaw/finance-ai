"""Single exploratory test of prioritizing eligible SPY over other eligible funds."""
import json
from pathlib import Path
from statistics import median

from .cross_market import select_target
from .rotation_attribution import aggregate, attribute
from .rotation_replay import challenger, liquidated, panel, read, rotation_stats
from .strategy_experiment import digest, simulate


def priority(history, strategy):
    stats = rotation_stats(history, strategy)
    return 'SPY' if stats['SPY']['eligible'] else select_target(strategy['symbols'], stats)


def screen(rows):
    result = {}
    for other in ('spy','challenger'):
        gaps = [r['priority']['net']-r[other]['net'] for r in rows]
        result[other] = dict(median_gap=median(gaps), wins=sum(v>0 for v in gaps))
    result['drawdown'] = {k: median(r[k]['drawdown'] for r in rows) for k in ('priority','spy')}
    result['passed'] = (result['drawdown']['priority'] > result['drawdown']['spy']
                        and min(result[k]['median_gap'] for k in ('spy','challenger')) > 0)
    return result


def main():
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = panel(directory, strategy['symbols'])
    report = dict(plan=read('config/spy_priority_v1.json'), inputs=inputs, strategy=strategy, periods={})
    for start, end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        rows = []
        for first in [d for d in days if start <= d <= end][:21]:
            args = (days,bars,strategy,first,end,'SPY',100,10)
            trial = simulate(*args,selector=priority)
            base = simulate(*args,selector=challenger)
            rows.append(dict(first=first, last=trial['end'],
                             priority=liquidated(trial['equity_curve'],trial['final_holding'] is not None,10),
                             challenger=liquidated(base['equity_curve'],base['final_holding'] is not None,10),
                             spy=liquidated(trial['benchmark_curve'],True,10),
                             attribution=attribute(trial,bars,10)))
        if len(rows) != 21:
            raise ValueError('Missing starts')
        result = screen(rows)
        report['periods'][start+'/'+end] = dict(rows=rows, result=result)
        print(start,end,result,aggregate([r['attribution'] for r in rows],'components'))
    path = directory/('priority-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
