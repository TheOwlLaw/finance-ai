"""Compare growth and equal weight directly using completed sessions."""
import json
from pathlib import Path
from statistics import median

from .config import Settings
from .insider_experiment import daily_prices
from .leadership_rotation import FUNDS, replay, signal
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import digest


def direct(prices, days, i):
    if i < 63:
        raise ValueError('Need 64 closes')
    def ratio(day):
        return prices['RSP'][day]['c'] / prices['QQQ'][day]['c']
    change = ratio(days[i]) / ratio(days[i-63]) - 1
    return ('RSP' if change > 0 else 'QQQ'), change


def data():
    path = Path('research_runs/leadership-20261217.json')
    if path.exists():
        raw = json.loads(path.read_bytes())
    else:
        settings = Settings.from_env()
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, 'sip')
        raw = market.daily_bars_batch(FUNDS, '2016-01-04', '2026-12-17T21:00:00Z')
    prices = {s: daily_prices(raw[s]) for s in FUNDS}
    days = sorted(prices['SPY'])
    if (days[0] != '2016-01-04' or days[-1] != '2026-12-17'
            or any(sorted(p) != days for p in prices.values())):
        raise ValueError('Misaligned data')
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open('x') as stream:
            json.dump(raw, stream, allow_nan=False)
    return days, prices, digest(raw)


def balanced(prices, window, bps):
    """Restore equal weights every 21 opens, paying fees only on traded value."""
    fee = bps / 10000
    funds = ('QQQ', 'RSP')
    shares = {s: 0.5 / ((1+fee)*prices[s][window[0]]['o']) for s in funds}
    for day in window[21::21]:
        a, b = (shares[s]*prices[s][day]['o'] for s in funds)
        # At equal final values, total traded dollars equal the original imbalance.
        each = (a+b-fee*abs(a-b))/2
        shares = {s: each/prices[s][day]['o'] for s in funds}
    return (1-fee)*sum(shares[s]*prices[s][window[-1]]['c'] for s in funds)-1


def main():
    days, prices, sha = data()
    print(sha, len(days))
    for i in (len(days)-2, len(days)-1):
        print(days[i], direct(prices, days, i), signal(prices, days, i))
    for start, end in [('2017','2023'), ('2023','2027'), ('2017','2027')]:
        for fee in (10, 30):
            rows = [replay(prices, days, start, end, offset, fee, selector=direct)
                    for offset in range(21)]
            period = [day for day in days if start <= day < end]
            for i, row in enumerate(rows):
                row['balanced'] = balanced(prices, period[i:], fee)
            print(start, end, fee,
                  {k:round(100*median(r[k] for r in rows), 2)
                   for k in ('strategy','drawdown','mix','balanced','SPY','QQQ')},
                  {k:sum(r['strategy'] > r[k] for r in rows) for k in ('mix','balanced','SPY','QQQ')})


if __name__ == '__main__':
    main()
