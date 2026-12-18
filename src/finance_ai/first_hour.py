"""Exploratory first-hour entry sensitivity. Never writes to the registered study."""
from datetime import timedelta
import json
from math import isfinite
from pathlib import Path

from .config import Settings
from .dollar_forward import REGISTRATION, FUNDS
from .leadership_forward import stamp
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now


def compare(raw, opening, bps):
    prices = {}
    for symbol in FUNDS:
        rows = raw[symbol]
        by_time = {parse_timestamp(row['t']): row for row in rows}
        if len(by_time) != len(rows):
            raise ValueError('Duplicate minute')
        prices[symbol] = {}
        for minute in (0, 5, 60):
            row = by_time.get(opening + timedelta(minutes=minute))
            if not row:
                raise ValueError(f'Missing {symbol} minute {minute}')
            value = float(row['o'])
            if not isfinite(value) or value <= 0:
                raise ValueError('Invalid price')
            prices[symbol][minute] = value
    result = {}
    fee = bps / 10000
    for offset in (0, 5):
        returns = {s: 100 * (p[60] * (1-fee) / (p[offset] * (1+fee)) - 1)
                   for s, p in prices.items()}
        result[offset] = dict(net_pct=returns, spy_minus_dbc_pp=returns['SPY']-returns['DBC'])
    return result


def main():
    record = json.loads(Path('research_runs/dollar-forward-v1/registration.json').read_bytes())
    payload = record['payload']
    if digest(payload) != REGISTRATION or record['sha'] != REGISTRATION:
        raise ValueError('Registration mismatch')
    opening = stamp(payload['calendar'][0], 'open')
    if utc_now() < opening + timedelta(minutes=77):
        raise ValueError('First hour unavailable')
    plan = payload['plan']
    settings = Settings.from_env()
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, feed=plan['feed'])
    end = opening + timedelta(minutes=60)
    raw = market.adjusted_minutes_batch(FUNDS, opening.isoformat(), end.isoformat())
    result = compare(raw, opening, plan['bps'])
    report = dict(registration=REGISTRATION, raw=raw, exploratory=result, observed=utc_now().isoformat())
    dest = Path('research_runs') / ('first-hour-' + digest(report)[:16] + '.json')
    with dest.open('x') as stream:
        json.dump(report, stream, allow_nan=False)
    print(result, dest)


if __name__ == '__main__':
    main()
