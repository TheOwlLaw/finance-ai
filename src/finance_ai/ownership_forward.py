"""Single exploratory AD observation, no orders or retrospective entry."""
from pathlib import Path

from .config import Settings
from .leadership_forward import evaluate
from .ownership_audit import ROOT
from .ownership_review import parse
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .timeutils import parse_timestamp, utc_now


def score(days, prices, bps):
    fee = bps/10000
    returns = {s: prices[s][days[-1]]['c']*(1-fee)/(prices[s][days[0]]['o']*(1+fee))-1
               for s in ('AD','SPY')}
    return dict(returns=returns, excess=returns['AD']-returns['SPY'])


def main():
    cfg = Settings.from_env()
    auth = cfg.alpaca_api_key,cfg.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    asset = broker.asset('AD')
    if asset['name'] != 'Array Digital Infrastructure, Inc.' or asset['symbol'] != 'AD':
        raise ValueError('Unexpected security')
    accession = '000110465926138316'
    filing = parse((ROOT/(accession+'.xml')).read_bytes(),'0000821130')
    plan = dict(first='2026-12-18', last='2026-12-24', sessions=5, feed='sip', bps=10,
                orders=False, accession=accession, filing=filing['xml_hash'],
                hypothesis='AD beats SPY from first adjusted open through fifth close after costs',
                selection='Exploratory manual equity mapping after reviewing the December 17 close')
    calendar = broker.calendar(plan['first'],plan['last'])
    clock = parse_timestamp(broker.clock()['timestamp'])
    if abs((utc_now()-clock).total_seconds())>30:
        raise ValueError('Clock mismatch')
    result = evaluate(plan,calendar,Path('research_runs/array-ownership-v1'),
                   AlpacaMarketData(*auth,feed='sip'),clock,funds=('AD','SPY'),score=score)
    if result['registration'] != '0c148cad4747c283220e09e60ca93d0644e794539bb9528e11e894e6a72246ec':
        raise ValueError('Unexpected registration')
    print(result)


if __name__ == '__main__':
    main()
