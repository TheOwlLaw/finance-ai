"""Research only. Test a rising-dollar filter on monthly momentum decisions."""
import json
from pathlib import Path

from .config import Settings
from .guidance_experiment import cache_calendar, cache_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .rotation_replay import compare, panel, read, summary
from .strategy_experiment import choose_target, digest

EXPOSED = ('DBC', 'GLD', 'EFA', 'EEM')


def filtered(history, strategy):
    pick = choose_target(history, strategy)
    if pick in EXPOSED and history['UUP'][-1] > history['UUP'][-22]:
        return 'SPY'
    return pick


def unconditional(history, strategy):
    pick = choose_target(history, strategy)
    return 'SPY' if pick in EXPOSED else pick


def main():
    strategy = read('config/paper_trial_v1.json')['strategy']
    symbols = strategy['symbols'] + ['UUP']
    plan = dict(market_data_start='2016-01-04', market_data_end_exclusive='2026-12-17',
                benchmark='SPY', issuers=[dict(symbol=s) for s in symbols])
    directory = Path('research_runs/dollar-filter-v1')
    directory.mkdir(parents=True, exist_ok=True)
    config = Settings.from_env()
    auth = config.alpaca_api_key, config.alpaca_secret_key
    cache_calendar(directory, plan, AlpacaPaperBroker(*auth).calendar)
    prices_plan = dict(plan, market_data_end_exclusive='2026-12-17T00:00:00Z')
    _, errors = cache_prices(directory/'prices', prices_plan, AlpacaMarketData(*auth,'sip'), lambda _: None)
    if errors:
        raise ValueError(sorted(errors))
    days, bars, inputs = panel(directory, symbols)
    if days[-1] != '2026-12-16':
        raise ValueError('Unexpected final session')
    history = {s:[bars[s][d]['c'] for d in days] for s in symbols}
    uup = history['UUP']
    current = dict(day=days[-1], dollar_return=uup[-1]/uup[-22]-1,
                   original=choose_target(history,strategy), filtered=filtered(history,strategy))
    print(current, flush=True)
    report = dict(inputs=inputs, strategy=strategy, exposed=EXPOSED, current=current, periods={})
    for start,end in [('2017-01-01',days[-1]), ('2017-01-01','2023-12-31'), ('2024-01-01',days[-1])]:
        rows = compare(days,bars,strategy,start,end,selector=filtered)
        control = compare(days,bars,strategy,start,end,selector=unconditional)
        gaps = sorted(a['challenger']['net']-b['challenger']['net'] for a,b in zip(rows,control,strict=True))
        print('vs unconditional',sum(x>0 for x in gaps),round(100*gaps[10],2),flush=True)
        report['periods'][start+'/'+end] = dict(filtered=rows,unconditional=control)
        print(start,end,summary(rows),flush=True)
    path = directory/('results-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__ == '__main__':
    main()
