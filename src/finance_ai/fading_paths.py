"""Read-only close-by-close loss analysis for the archived fading leader study."""
import json
from pathlib import Path
from statistics import median

from .fading_leader import digest, outcome
from .insider_experiment import daily_prices


def paths(days, bars, row, cost):
    i = days.index(row['day'])
    if i + 21 >= len(days) or outcome(days, bars, i, row['symbol'], cost) != row:
        raise ValueError('Historical endpoints differ')
    rate = cost / 10000

    def minimum(symbol):
        basis = bars[symbol][row['entry']]['o'] * (1 + rate)
        return min([0.0] + [bars[symbol][d]['c'] * (1 - rate) / basis - 1
                            for d in days[i+1:i+22]])

    return minimum(row['symbol']), minimum('SPY')


def summarize(days, bars, rows, cost):
    if not rows:
        return dict(n=0)
    losses = [paths(days, bars, row, cost) for row in rows]
    return dict(n=len(rows), median_low_pct=round(100*median(a for a,b in losses), 2),
                worst_pct=round(100*min(a for a,b in losses), 2),
                spy_median_low_pct=round(100*median(b for a,b in losses), 2),
                deeper_than_spy=sum(a < b for a,b in losses),
                recovered_to_profit=sum(a < 0 and row['leader'] > 0
                                        for (a,b),row in zip(losses,rows)))


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('report', type=Path)
    path = parser.parse_args().report
    root = path.parent
    report = json.loads(path.read_bytes())
    if digest(report)[:16] != path.stem:
        raise ValueError('Report mismatch')
    bars = {}
    for symbol in report['strategy']['symbols']:
        raw = json.loads((root / 'prices' / (symbol + '.json')).read_bytes())
        plan = report['plan']
        bars[symbol] = {d: bar for d, bar in daily_prices(raw['bars']).items()
                        if plan['market_data_start'] <= d < plan['market_data_end_exclusive']}
    if digest(bars) != report['inputs']:
        raise ValueError('Price panel mismatch')
    days = sorted(bars['SPY'])
    for name, group in report['groups'].items():
        print(name, summarize(days, bars, group['rows'], report['plan']['cost_bps']))


if __name__ == '__main__':
    main()
