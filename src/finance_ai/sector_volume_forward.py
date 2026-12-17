"""Register and score a read-only five-session sector volume forecast."""
import json
from pathlib import Path

from .config import Settings
from .leadership_forward import evaluate, refresh_registered
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .sector_volume import FUNDS, HOLD, classify, digest, panel
from .timeutils import parse_timestamp, utc_now


REGISTRATION = 'ef137470156600d326d5d69225b6906dbdfeb91a7f776853e90821f6374f0a82'


def refresh(root, broker, market):
    plan = json.loads((root/'config/sector_volume_forward_v1.json').read_bytes())
    return refresh_registered(root, broker, market, plan, 'sector-volume-forward-v1',
                              REGISTRATION, funds=FUNDS, score=score)


def score(days, prices, bps):
    fee = bps / 10000
    returns = {s: prices[s][days[-1]]['c']*(1-fee)/(prices[s][days[0]]['o']*(1+fee))-1
               for s in FUNDS}
    return dict(returns=returns, positive=returns['SPY'] > 0 if len(days)==HOLD else None,
                gaps={s: returns['SPY']-returns[s] for s in ('DBC','IEF')})


def main():
    plan = json.loads(Path('config/sector_volume_forward_v1.json').read_bytes())
    days, raw = panel()
    i = len(days)-1
    today = classify(raw, i)
    if (days[i] != plan['signal'] or digest(raw) != plan['inputs'] or plan['sessions'] != HOLD
            or not classify(raw, i-1)['rally'] or not today['rally'] or len(today['strong']) < 5):
        raise ValueError('Signal mismatch')
    cfg = Settings.from_env()
    auth = cfg.alpaca_api_key, cfg.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    calendar = broker.calendar(plan['signal'], plan['last'])
    if calendar[0]['date'] != plan['signal']:
        raise ValueError('Signal session missing')
    now = parse_timestamp(broker.clock()['timestamp'])
    if abs((utc_now()-now).total_seconds()) > 30:
        raise ValueError('Broker clock mismatch')
    directory = Path('research_runs')/plan['id']
    record = json.loads((directory/'registration.json').read_bytes())
    if digest(record['payload']) != REGISTRATION:
        raise ValueError('Changed registration')
    print(evaluate(plan, calendar[1:], directory,
                   AlpacaMarketData(*auth, feed='sip'), now, funds=FUNDS, score=score))


if __name__ == '__main__':
    main()
