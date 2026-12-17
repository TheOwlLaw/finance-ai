"""Read-only quote diagnostic for archived picks. Never writes trial results."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path

from .config import Settings
from .inventory_quotes import boundary
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now


class PendingReplay(ValueError):
    pass


def compare(record, cfg, broker, market, now, *, closing=False):
    payload = record['payload']
    opening = parse_timestamp(payload['next_open']).astimezone(NY)
    observed = parse_timestamp(payload['observed']).astimezone(NY)
    picks = payload['result']
    day = opening.date().isoformat()
    if (digest(payload) != record['sha'] or observed >= opening
            or not picks['day'] <= observed.date().isoformat() <= day or picks['day'] >= day):
        raise ValueError('Invalid pre-open forecast')
    entry = opening + timedelta(minutes=6)
    end = opening.replace(hour=12, minute=0, second=0, microsecond=0)
    if market.feed != 'sip':
        raise ValueError('Delayed SIP quotes required')
    if now < end + timedelta(minutes=16):
        raise PendingReplay('Waiting for delayed quotes')
    sessions = broker.calendar(picks['day'], day)
    if [s['date'] for s in sessions] != [picks['day'], day]:
        raise ValueError('Expected consecutive sessions')
    def at(key):
        return datetime.fromisoformat(day+'T'+sessions[-1][key]).replace(tzinfo=NY)
    if closing:
        end = at('close') - timedelta(seconds=5)
        if now < at('close') + timedelta(minutes=16):
            raise PendingReplay('Waiting for closing quotes')
    if opening != at('open') or not entry < end <= at('close'):
        raise ValueError('Invalid session bounds')
    symbols = tuple(dict.fromkeys([cfg['benchmark'], picks['original'], picks['target']]))
    if not set(symbols).issubset(cfg['strategy']['symbols']):
        raise ValueError('Requires invested ETF picks')
    limits = dict(max_age_seconds=cfg['max_quote_age_seconds'],
                  max_spread_bps=cfg['max_spread_bps'], max_skew_seconds=cfg['max_mark_skew_seconds'])
    first = boundary(market, entry, limits, symbols)
    last = boundary(market, end, limits, symbols)
    returns = {s: last[s]['bid']/first[s]['ask']-1 for s in symbols}
    return dict(kind='hypothetical_before_fees', forecast=record['sha'], original=picks['original'],
                target=picks['target'], benchmark=cfg['benchmark'], entry=entry.isoformat(),
                end=end.isoformat(), first=first, last=last, returns=returns)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('forecast', type=Path)
    args = parser.parse_args()
    settings = Settings.from_env()
    auth = settings.alpaca_api_key, settings.alpaca_secret_key
    trial = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    print(json.dumps(compare(json.loads(args.forecast.read_bytes()), trial, AlpacaPaperBroker(*auth),
                             AlpacaMarketData(*auth, 'sip'), utc_now()), indent=2))
