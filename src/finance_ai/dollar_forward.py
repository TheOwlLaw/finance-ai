"""Read-only, fixed SPY versus DBC comparison for the December 16 signal."""
import json
from pathlib import Path

from .config import Settings
from .leadership_forward import evaluate, refresh_registered
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .timeutils import parse_timestamp, utc_now

FUNDS = ('SPY','DBC')
REGISTRATION = '8f2597932b9f038f77cf6a869566ca1d207774c83c50598a1c6cf4fbb3c048f6'


def score(days, prices, bps):
    fee = bps/10000
    returns = {s:prices[s][days[-1]]['c']*(1-fee)/(prices[s][days[0]]['o']*(1+fee))-1
               for s in FUNDS}
    return dict(returns=returns, excess=returns['SPY']-returns['DBC'])


def refresh(root,broker,market):
    plan = json.loads((root/'config/dollar_forward_v1.json').read_bytes())
    return refresh_registered(root,broker,market,plan,'dollar-forward-v1',REGISTRATION,
                              funds=FUNDS,score=score)


def main():
    plan = json.loads(Path('config/dollar_forward_v1.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    calendar = broker.calendar(plan['first'],plan['last'])
    market = AlpacaMarketData(*auth,feed=plan['feed'])
    clock = parse_timestamp(broker.clock()['timestamp'])
    if abs((utc_now()-clock).total_seconds())>30:
        raise ValueError('broker clock mismatch')
    print(evaluate(plan,calendar,Path('research_runs')/plan['id'],market,clock,
                   funds=FUNDS,score=score))


if __name__=='__main__':
    main()
