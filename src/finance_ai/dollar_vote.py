"""Bound the dollar vote by forcing it off and on at every split decision."""
import json
from pathlib import Path
from statistics import median

from .rotation_replay import compare
from .signal_overlap import majority
from .strategy_experiment import digest
from .volume_confirmation import read, with_volume


def paired(actual, control):
    if not actual or len(actual) != len(control):
        raise ValueError('Missing comparison')
    gaps = []
    for a, b in zip(actual, control):
        if any(a[k] != b[k] for k in ('start', 'end', 'spy', 'momentum')):
            raise ValueError('Unmatched schedules')
        gaps.append(a['challenger']['net'] - b['challenger']['net'])
    return dict(wins=sum(g > 0 for g in gaps), median_pp=round(100 * median(gaps), 2))


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = with_volume(directory, strategy['symbols'] + ['UUP'])
    report = dict(inputs=inputs, strategy=strategy, cost_bps=10, periods={})
    for start, end in [('2017-01-01', days[-1]), ('2017-01-01', '2023-12-31'),
                       ('2024-01-01', days[-1])]:
        runs = {}
        for key, selector in [('actual', majority), ('off', lambda h, s: majority(h, s, dollar=False)),
                              ('on', lambda h, s: majority(h, s, dollar=True))]:
            runs[key] = compare(days, bars, strategy, start, end, selector=selector)
        report['periods'][start + '/' + end] = runs
        print(start, end, {k: paired(runs['actual'], runs[k]) for k in ('off', 'on')}, flush=True)
    path = directory / ('dollar-vote-' + digest(report)[:16] + '.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report, stream, allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
