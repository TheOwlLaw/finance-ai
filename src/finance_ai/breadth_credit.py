"""Context for the forward forecast using matched, nonoverlapping windows."""
import json
from pathlib import Path
from statistics import fmean, median

from .config import Settings
from .cross_market import forecast
from .guidance_experiment import cache_calendar, cache_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest, NY
from .timeutils import parse_timestamp


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def episodes(days, prices, sectors):
    groups = {name:[] for name in ('all_zero','falling','nondeclining')}
    for i in range(126,len(days)-21):
        day = days[i]
        if any(prices[s][day]['c'] > fmean(prices[s][d]['c'] for d in days[i-49:i+1]) for s in sectors):
            continue
        ratio = lambda d: prices['HYG'][d]['c']/prices['LQD'][d]['c']
        groups['all_zero'].append(i)
        groups['falling' if ratio(day)<ratio(days[i-21]) else 'nondeclining'].append(i)
    return groups


def independent_starts(indices):
    selected = []
    for i in indices:
        if not selected or i-selected[-1]>=21:
            selected.append(i)
    return selected


def measure(i, days, prices, raw, shadow, strategy):
    history = days[i-126:i+1]
    signal = forecast(shadow,strategy,history,{s:[bars[d] for d in history] for s,bars in raw.items()})
    if signal['above50']:
        raise ValueError('Breadth mismatch')
    entry, exit_day = days[i+1], days[i+21]
    def net(s):
        return prices[s][exit_day]['c']*.999/(prices[s][entry]['o']*1.001)-1 if s else 0.
    return dict(day=days[i],entry=entry,exit=exit_day,target=signal['target'],original=signal['original'],
                ief=net('IEF'),dbc=net('DBC'),spy=net('SPY'),shadow=net(signal['target']),momentum=net(signal['original']))


def load_panel():
    plan = read('config/breadth_credit_v1.json')
    shadow = read('config/cross_market_shadow_v1.json')
    strategy = read('config/paper_trial_v1.json')['strategy']
    symbols = shadow['symbols']+shadow['sectors']+shadow['context']
    plan['issuers'] = [dict(symbol=s) for s in symbols]
    directory = Path('research_runs')/plan['id']
    directory.mkdir(exist_ok=True)
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    days = cache_calendar(directory,plan,AlpacaPaperBroker(*auth).calendar)
    prices,errors = cache_prices(directory/'prices',plan,AlpacaMarketData(*auth,'sip'),lambda _:None)
    if errors or any(set(p)!=set(days) for p in prices.values()):
        raise ValueError(f'Incomplete panel {sorted(errors)}')
    raw = {}
    for s in symbols:
        rows = read(directory/'prices'/(s+'.json'))['bars']
        raw[s] = {parse_timestamp(b['t']).astimezone(NY).date().isoformat():b for b in rows}
    return directory, plan, shadow, strategy, days, prices, raw


def main():
    directory, plan, shadow, strategy, days, prices, raw = load_panel()
    report = dict(plan=plan,shadow=shadow,strategy=strategy,inputs=digest(raw),groups={})
    for name, indices in episodes(days,prices,shadow['sectors']).items():
        rows = [measure(i,days,prices,raw,shadow,strategy) for i in independent_starts(indices)]
        report['groups'][name] = dict(day_count=len(indices),episodes=rows)
        print(name,len(indices),len(rows))
        for a,b in [('ief','spy'),('ief','dbc'),('shadow','momentum'),('shadow','spy')]:
            values = [r[a]-r[b] for r in rows]
            if values:
                print(a,b,'wins',sum(v>0 for v in values),'median pp',round(100*median(values),2))
        print('IEF picks',sum(r['target']=='IEF' for r in rows))
    path = directory/f'result-{digest(report)[:16]}.json'
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
