"""Sensitivity to changing the seven non-benchmark ETFs, with fixed dates and rules."""
from pathlib import Path
import json
from statistics import median, correlation

from .config import Settings
from .leader_retention import signals, carried
from .leadership_ramp import ramp
from .providers.alpaca_data import AlpacaMarketData
from .rotation_replay import panel, read
from .strategy_experiment import digest, normalize_bars

PROXIES = dict(QQQ='VUG', EFA='VEA', EEM='VWO', IEF='VGIT', TLT='VGLT', GLD='IAU', DBC='GSG')


def load(days, directory):
    path = directory/'proxies-v1.json'
    symbols = sorted(['SPY',*PROXIES.values()])
    if not path.exists():
        settings = Settings.from_env()
        market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,feed='sip')
        raw = market.daily_bars_batch(symbols,days[0],'2026-12-17T00:00:00Z')
        with path.open('x') as stream:
            json.dump(dict(raw=raw,sha=digest(raw)),stream,allow_nan=False)
    record = read(path)
    if digest(record['raw']) != record['sha']:
        raise ValueError('Archive mismatch')
    sessions,bars = normalize_bars(record['raw'],symbols,'SPY')
    if days != sessions or any(sorted(bars[s])!=days for s in symbols):
        raise ValueError('Incomplete coverage')
    return bars,record['sha']


def similarity(days, left, right):
    def returns(series):
        return [series[b]['c']/series[a]['c']-1 for a,b in zip(days,days[1:])]
    a,b = returns(left),returns(right)
    return dict(correlation=round(correlation(a,b),4),
                direction=round(sum((x>0)==(y>0) for x,y in zip(a,b))/len(a),4))


def run(days,bars,strategy):
    entries,eligible = signals(days,bars,strategy)
    passive = dict.fromkeys(days,'SPY')
    result = {}
    for start,end in [('2017','2023-12-31'),('2024',days[-1]),('2017',days[-1])]:
        period = [day for day in days if start<=day<=end]
        rows = []
        for i in range(21):
            window = period[i:]
            picks = carried(window,entries,eligible,21)
            model = ramp(window,bars,picks,21,10)
            benchmark = ramp(window,bars,passive,21,10)
            rows.append(dict(start=window[0],model=model,benchmark=benchmark,
                             gap=model['net']-benchmark['net']))
        result[start+'/'+end] = rows
        print(start,end,round(median(r['gap'] for r in rows),2),sum(r['gap']>0 for r in rows),
              [round(median(r['model'][k] for r in rows),2) for k in ('net','drawdown','trades')],flush=True)
    return result


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,original,source = panel(directory,strategy['symbols'])
    alt,other = load(days,directory)
    if any(original['SPY'][d][k]!=alt['SPY'][d][k] for d in days for k in ('o','c')):
        raise ValueError('Benchmark revisions')
    report = dict(source=source,other=other,proxies=PROXIES,results={})
    report['similarity'] = {s:similarity(days,original[s],alt[t]) for s,t in PROXIES.items()}
    print(report['similarity'],flush=True)
    for name, replacements in [('all',PROXIES),('growth',{'QQQ':'VUG'}),('commodities',{'DBC':'GSG'})]:
        symbols = [replacements.get(s,s) for s in strategy['symbols']]
        bars = {s:(original if s in original else alt)[s] for s in symbols}
        print(name,flush=True)
        report['results'][name] = run(days,bars,dict(strategy,symbols=symbols))
    path = directory/('proxy-study-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
