"""Research a SPY default with unanimous cross-asset leadership."""
import json
from pathlib import Path

from .rotation_replay import compare, panel, read, summary
from .strategy_experiment import digest

HORIZONS = (21, 63, 126)


def select(history, strategy):
    symbols = strategy['symbols']
    if 'SPY' not in symbols or any(len(history[s]) <= max(HORIZONS) for s in symbols):
        raise ValueError('Need SPY and complete history')
    winners = []
    for h in HORIZONS:
        scores = {s: history[s][-1]/history[s][-1-h] for s in symbols}
        top = max(scores.values())
        leaders = [s for s in symbols if scores[s] == top]
        if top <= 1 or len(leaders) != 1:
            return 'SPY'
        winners.append(leaders[0])
    return winners[0] if len(set(winners)) == 1 else 'SPY'


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = panel(directory, strategy['symbols'])
    history = {s:[bars[s][day]['c'] for day in days] for s in strategy['symbols']}
    report = dict(inputs=inputs, strategy=strategy, horizons=HORIZONS, bps=10,
                  asof=days[-1], pick=select(history,strategy), periods={})
    print(days[-1], report['pick'], flush=True)
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        rows = compare(days,bars,strategy,start,end,selector=select)
        report['periods'][start+'/'+end] = rows
        print(start,end,summary(rows),flush=True)
    path = directory / ('unanimous-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
