"""Offline monthly rotation on the archived breadth panel."""
import json
from pathlib import Path
from types import SimpleNamespace

from .guidance_experiment import cache_calendar, cache_prices
from .strategy_experiment import digest


def rebalance(values, selected, fee):
    """Solve target value plus fees on absolute changes = available equity."""
    equity = sum(values.values())
    target = equity
    for _ in range(20):
        weight = target / len(selected)
        volume = sum(abs((weight if s in selected else 0) - value)
                     for s, value in values.items())
        target = equity - volume * fee
    return {s: target / len(selected) if s in selected else 0 for s in values}


def simulate(days, prices, symbols, bounds, lookback, count, bps):
    fee = bps / 10000
    shares = dict.fromkeys(symbols, 0.)
    peak, drawdown = 1., 0.
    trades = {}
    indices = [i for i, d in enumerate(days) if bounds[0] <= d <= bounds[1]]
    if not indices or indices[0] <= lookback or not 1 <= count <= len(symbols):
        raise ValueError('Invalid rotation universe or inadequate history')
    for i in indices:
        day = days[i]
        if i == indices[0] or day[:7] != days[i-1][:7]:
            def rank(s):
                return (-prices[s][days[i-1]]['c'] / prices[s][days[i-1-lookback]]['c'], s)

            selected = sorted(symbols, key=rank)[:count]
            trades[day] = selected
            opens = {s: prices[s][day]['o'] for s in symbols}
            values = {s: shares[s] * opens[s] for s in symbols}
            if i == indices[0]:
                targets = {s: float(s in selected) / count / (1 + fee) for s in symbols}
            else:
                targets = rebalance(values, selected, fee)
            shares = {s: targets[s] / opens[s] for s in symbols}
        equity = sum(shares[s] * prices[s][day]['c'] for s in symbols)
        if i == indices[-1]:
            equity *= 1 - fee
        peak = max(peak, equity)
        drawdown = max(drawdown, 1 - equity / peak)
    return dict(total_return=equity - 1, drawdown=drawdown, selections=trades)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    rule = read(Path('config/sector_rotation_v1.json'))
    source = Path('research_runs') / rule['source']
    panel = read(source)
    plan = read(source.parent / 'declaration.json')['plan']
    days = cache_calendar(source.parent, plan, None)
    prices, failures = cache_prices(source.parent / 'prices', plan, SimpleNamespace(feed='sip'), lambda _: None)
    if (failures or digest(panel)[:16] != source.stem[7:] or digest(plan) != panel['plan_hash']
            or digest(days) != panel['calendar_hash']
            or {s: digest(p) for s, p in prices.items()} != panel['price_hashes']):
        raise ValueError('Archive differs from the declared panel')
    symbols = [r['symbol'] for r in plan['issuers']]
    results = []
    for period, bounds in plan['periods'].items():
        spy = simulate(days, prices, ['SPY'], bounds, rule['lookback'], 1, 0)
        for cost in plan['cost_bps_each_side']:
            rotation, equal = [simulate(days, prices, symbols, bounds, rule['lookback'], k, cost)
                               for k in (rule['count'], len(symbols))]
            passed = (rotation['total_return'] > max(equal['total_return'], spy['total_return'])
                      and rotation['drawdown'] <= spy['drawdown'])
            results.append(dict(period=period, bps=cost, rotation=rotation, equal=equal, spy=spy, passes=passed))
            print(period, cost, *[f"{b['total_return']:.2%}/{b['drawdown']:.2%}"
                                  for b in (rotation, equal, spy)], passed)
    report = dict(rule=rule, results=results, passes=all(r['passes'] for r in results))
    path = Path('research_runs') / f'rotation-{digest(report)[:16]}.json'
    if not path.exists():
        with path.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
