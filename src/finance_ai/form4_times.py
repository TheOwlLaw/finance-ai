"""Compare fixed intraday quote times on the same five pre-forecast sessions."""
from pathlib import Path
from statistics import median
from time import sleep

from .form4_forward import clients
from .form4_liquidity import inspect, sample, read
from .form4_followup import archived
from .afternoon_breadth import at, load, store
from .timeutils import parse_timestamp

ROOT = Path('research_runs/form4-times')
CLOCKS = ('09:35','10:30','13:00','15:30','15:59:55')
CONTROL = ('PFE','DIS')


def groups():
    prior = read(Path('.'),'prior.json')
    return sorted(prior['days']), dict(basket=sorted(set(prior['assets'])-{'SPY'}),
                                       later=sorted(r['Symbol'] for r in archived(Path('.'))),
                                       comparison=list(CONTROL))


def collect(days, sets, market):
    ROOT.mkdir(parents=True,exist_ok=True)
    symbols = ['SPY'] + [s for group in sets.values() for s in group]
    if len(set(symbols))!=11 or len(days)!=5:
        raise ValueError('Incomplete panel')
    for clock in CLOCKS:
        for day in days:
            path = ROOT/(day+'-'+clock.replace(':','')+'.json')
            if path.exists():
                continue
            when = at(day,clock)
            quotes = sample(market,when,symbols)
            store(path,dict(when=when.isoformat(),quotes=quotes))
            print(day,clock,flush=True)
            sleep(1)


def summarize(points, symbols):
    passed = {s:0 for s in symbols}
    spreads = []
    missing = wide = skew = 0
    for quotes in points:
        spy = quotes['SPY']
        if not inspect(spy,spy)[1]:
            raise ValueError('Invalid benchmark')
        for s in symbols:
            spread,ok = inspect(quotes[s],spy)
            if spread is None:
                missing += 1
            else:
                spreads.append(spread)
                if ok:
                    passed[s] += 1
                elif spread>15:
                    wide += 1
                else:
                    skew += 1
    return dict(passes=sum(passed.values()),missing=missing,wide=wide,skew=skew,
                median_bp=round(median(spreads),2) if spreads else None,by_symbol=passed)


def results(days, sets):
    for clock in CLOCKS:
        points = []
        for day in days:
            data = load(ROOT/(day+'-'+clock.replace(':','')+'.json'))
            if data['when']!=at(day,clock).isoformat():
                raise ValueError('Quote time mismatch')
            expected = {'SPY'} | {s for group in sets.values() for s in group}
            if set(data['quotes']) != expected:
                raise ValueError('Incomplete quote panel')
            for quote in data['quotes'].values():
                if 'error' not in quote and not (0 < (at(day,clock)-parse_timestamp(quote['time'])).total_seconds() <= 15
                        and 0 < quote['bid'] <= quote['ask']):
                    raise ValueError('Invalid archived quote')
            points.append(data['quotes'])
        yield clock,{key:summarize(points,group) for key,group in sets.items()}


if __name__=='__main__':
    dates, sets = groups()
    collect(dates,sets,clients()[1])
    for clock, rows in results(dates, sets):
        print(clock,rows)
