"""Matched 21-session SPY substitutions, separated by original momentum pick."""
import json
from pathlib import Path
from statistics import fmean, median

from .dollar_filter import EXPOSED, filtered
from .rotation_replay import panel, read
from .strategy_experiment import choose_target, digest


def observations(days, bars, strategy):
    rows = []
    start = next(i for i,d in enumerate(days) if d >= '2017-01-01')
    for i in range(max(strategy['lookback'], 21, start-1), len(days)-21):
        history = {s:[bars[s][d]['c'] for d in days[i-max(strategy['lookback'],21):i+1]]
                   for s in bars}
        pick = choose_target(history, strategy)
        if pick not in EXPOSED:
            continue
        first, last = days[i+1], days[i+21]

        def net(symbol):
            return bars[symbol][last]['c']*.999/(bars[symbol][first]['o']*1.001)-1

        rows.append(dict(index=i, phase=(i+1-start)%21, signal=days[i], entry=first,
                         exit=last, pick=pick, rising=filtered(history,strategy)=='SPY',
                         gap_pp=100*(net('SPY')-net(pick))))
    return rows


def analyze(rows):
    # Select nonoverlapping windows before looking at UUP or outcomes.
    spaced = []
    for row in rows:
        if not spaced or row['index'] >= spaced[-1]['index']+21:
            spaced.append(row)
    result = {}
    for rising in (True,False):
        gaps = [r['gap_pp'] for r in spaced if r['rising']==rising]
        result['rising' if rising else 'other'] = dict(
            n=len(gaps), wins=sum(g>0 for g in gaps),
            median_pp=round(median(gaps),3) if gaps else None)
    differences = []
    rising_means = []
    for phase in range(21):
        group = [r for r in rows if r['phase']==phase]
        up = [r['gap_pp'] for r in group if r['rising']]
        other = [r['gap_pp'] for r in group if not r['rising']]
        if up and other:
            rising_means.append(fmean(up))
            differences.append(fmean(up)-fmean(other))
    result.update(rising_positive=sum(x>0 for x in rising_means),
                  rising_mean_median_pp=round(median(rising_means),3) if rising_means else None,
                  phases=len(differences), positive=sum(d>0 for d in differences),
                  median_difference_pp=round(median(differences),3) if differences else None)
    return result


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols']+['UUP'])
    rows = observations(days,bars,strategy)
    report = dict(inputs=inputs, strategy=strategy, rows=rows, summaries={})
    for pick in EXPOSED:
        group = [r for r in rows if r['pick']==pick]
        report['summaries'][pick] = analyze(group)
        print(pick,analyze(group))
        if pick=='DBC':
            for year in sorted({r['entry'][:4] for r in group}):
                stats = analyze([r for r in group if r['entry'][:4]!=year])
                report.setdefault('dbc_omissions',{})[year] = stats
                print('omit entry year',year,stats['rising_positive'],stats['rising_mean_median_pp'])
    path = directory/('attribution-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
