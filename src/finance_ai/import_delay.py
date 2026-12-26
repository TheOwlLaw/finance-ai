"""Delayed entry after BLS import reports. No release-day prices enter returns."""
import json
from statistics import fmean, median

from .import_prices import load_panel, digest


def delayed(rows, days, prices, sessions):
    index = {day: i for i, day in enumerate(days)}
    if days != sorted(index) or sessions < 1:
        raise ValueError('Unexpected calendar or horizon')
    result = []
    for row in rows:
        i = index[row['day']]
        if i + sessions >= len(days):
            continue
        start, end = days[i+1], days[i+sessions]
        def gross(symbol):
            return prices[symbol][end]['c'] / prices[symbol][start]['o']
        dbc, spy = gross('DBC'), gross('SPY')
        result.append(dict(day=row['day'], change=row['change'], start=start, end=end,
                           net_pp=100*(dbc*.999/1.001-spy), gross_pp=100*(dbc-spy)))
    return result


def main():
    directory, _, _, _, days, prices, raw = load_panel()
    source = json.loads((directory/'import-direction-f4bc426e3c91a0e4.json').read_bytes())
    if digest(source)[:16] != 'f4bc426e3c91a0e4' or digest(raw) != source['panel']:
        raise ValueError('Source changed')
    report = dict(source=digest(source), horizons={})
    for horizon in (1, 5):
        rows = delayed(source['rows'], days, prices, horizon)
        report['horizons'][str(horizon)] = rows
        for start, end in [('2016','2023'), ('2023','2027')]:
            for higher in (True, False):
                group = [r for r in rows if start <= r['day'] and r['end'] < end
                         and (r['change'] > 0) == higher]
                values = [r['net_pp'] for r in group]
                print(horizon, start, 'up' if higher else 'down', sum(v>0 for v in values),
                      len(values), round(fmean(values),3), round(median(values),3),
                      round(fmean(r['gross_pp'] for r in group),3))
    path = directory / ('import-delay-' + digest(report)[:16] + '.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report, stream, allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
