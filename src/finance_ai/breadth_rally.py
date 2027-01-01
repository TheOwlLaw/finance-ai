"""Broad one-day rallies below sector trends, retrospective diagnostics only."""
import json
from statistics import median

from .breadth_credit import episodes, independent_starts, load_panel, measure
from .strategy_experiment import digest


def rallies(indices, days, prices, sectors):
    return [i for i in indices if all(prices[s][days[i]]['c'] > prices[s][days[i-1]]['c']
                                      for s in sectors)]


def summarize(rows):
    result = {}
    for leg in ('momentum', 'shadow', 'dbc'):
        gaps = [r[leg]-r['spy'] for r in rows]
        result[leg] = dict(wins=sum(x>0 for x in gaps),
                           median_gap_pp=100*median(gaps) if gaps else None)
    result['spy'] = dict(positive=sum(r['spy']>0 for r in rows),
                         median_pct=100*median(r['spy'] for r in rows) if rows else None)
    return result


def main():
    directory, plan, shadow, strategy, days, prices, raw = load_panel()
    sectors = shadow['sectors']
    weak = episodes(days,prices,sectors)['all_zero']
    hits = rallies(weak,days,prices,sectors)
    rows = [measure(i,days,prices,raw,shadow,strategy) for i in independent_starts(hits)]
    report = dict(rule='all-sectors-up-zero-above50-v1', inputs=digest(raw), plan=plan,
                  shadow=shadow, strategy=strategy, matches=[days[i] for i in hits],
                  episodes=rows, summary=summarize(rows))
    dest = directory/f'rally-{digest(report)[:16]}.json'
    if not dest.exists():
        with dest.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(days[0],days[-1],len(weak),len(hits),len(rows),dest)
    print(report['summary'])
    for r in rows:
        print(r['day'],r['original'],r['target'],round(100*r['spy'],2),round(100*r['momentum'],2))


if __name__=='__main__':
    main()
