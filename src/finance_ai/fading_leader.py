"""Historical context for fading momentum. No order or ledger writes."""
import json
from pathlib import Path
from statistics import median

from .breadth_credit import independent_starts, read
from .config import Settings
from .guidance_experiment import cache_calendar, cache_prices
from .momentum_context import explain
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest


def cohorts(context):
    symbol = context['original']
    if not symbol:
        return []
    row = context['rows'][symbol]
    if row['recent'] >= 0 or row['month'] >= 0:
        return []
    names = ['fading']
    if context['positive'] == 1:
        names.append('sole_positive_fading')
    if symbol == 'DBC':
        names += ['dbc_'+key for key in names]
    return names


def outcome(days, bars, index, symbol, cost_bps):
    entry, exit_day = days[index+1], days[index+21]
    rate = cost_bps/10000
    def net(s):
        return bars[s][exit_day]['c']*(1-rate)/(bars[s][entry]['o']*(1+rate))-1
    return dict(day=days[index],entry=entry,exit=exit_day,symbol=symbol,
                leader=net(symbol),spy=net('SPY'))


def evaluate(days, bars, plan, strategy):
    groups = {k:[] for k in plan['cohorts']}
    leaders = {}
    for i in range(126,len(days)):
        history = {s:[bars[s][d]['c'] for d in days[i-126:i+1]] for s in strategy['symbols']}
        context = explain(history,strategy)
        leaders[i] = context['original']
        for name in cohorts(context):
            groups[name].append(i)
    report = dict(latest=days[-1],leader=context['original'],matches=cohorts(context),groups={})
    for key, dates in groups.items():
        mature = [i for i in dates if i+21<len(days)]
        rows = [outcome(days,bars,i,leaders[i],plan['cost_bps']) for i in independent_starts(mature)]
        vs_spy = median(r['leader']-r['spy'] for r in rows) if rows else None
        vs_cash = median(r['leader'] for r in rows) if rows else None
        status = 'inconclusive'
        if len(rows)>=20:
            status = 'warning' if max(vs_cash,vs_spy)<0 else 'unsupported'
        report['groups'][key] = dict(days=len(dates),mature_days=len(mature),windows=len(rows),
                                     median_vs_spy=vs_spy,median_vs_cash=vs_cash,status=status,rows=rows)
    return report


class SettledHistory(AlpacaMarketData):
    def daily_bars(self, symbol, start, end):
        if end != '2026-12-16':
            raise ValueError('Unexpected cutoff')
        return super().daily_bars(symbol,start,'2026-12-15T23:59:59Z')


def main():
    plan = read('config/fading_leader_v1.json')
    strategy = read('config/paper_trial_v1.json')['strategy']
    plan.update(market_data_start='2016-01-04',market_data_end_exclusive='2026-12-16',
                issuers=[dict(symbol=s) for s in strategy['symbols']],benchmark='SPY')
    directory = Path('research_runs')/plan['id']
    directory.mkdir(parents=True,exist_ok=True)
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    days = cache_calendar(directory,plan,AlpacaPaperBroker(*auth).calendar)
    bars, errors = cache_prices(directory/'prices',plan,SettledHistory(*auth,'sip',timeout=30),lambda _:None)
    if errors or any(set(b)!=set(days) for b in bars.values()) or days[-1]!='2026-12-15':
        raise ValueError(f'Incomplete panel {sorted(errors)}')
    report = evaluate(days,bars,plan,strategy)
    report.update(inputs=digest(bars),strategy=strategy,plan=plan)
    print(report['latest'],report['leader'],report['matches'])
    for key,group in report['groups'].items():
        print(key,{k:v for k,v in group.items() if k!='rows'})
    path = directory/(digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
