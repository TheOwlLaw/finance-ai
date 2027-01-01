"""One frozen, exploratory Form 4 basket. Never submit orders."""
import json
from pathlib import Path
from statistics import fmean
import sys
from time import sleep

from .config import Settings
from .form4_intake import LINK, report
from .leadership_forward import evaluate, refresh_registered
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

NAME = 'form4-forward-v1'
START = '2026-12-17T21:00:00Z'
CUTOFF = '2026-12-17T22:20:00Z'
DIRECTORY = Path('research_runs')/NAME


def basket(rows, mapping):
    issuers = {}
    symbols = {}
    for row in rows:
        if not (parse_timestamp(START) <= parse_timestamp(row['Published UTC'])
                <= parse_timestamp(row['Screened UTC']) <= parse_timestamp(CUTOFF)):
            continue
        link = LINK.fullmatch(row['SEC'])
        symbol = row['Symbol']
        cik = int(link[1])
        if (mapping.get(symbol) != {cik} or symbol=='SPY'
                or symbols.setdefault(cik,symbol)!=symbol):
            raise ValueError('Ambiguous issuer')
        issuers.setdefault(symbol,set()).add(link[2])
    if not issuers:
        raise ValueError('Empty basket')
    return {s:sorted(ids) for s,ids in sorted(issuers.items())}


def score(days, prices, bps):
    gross = {s:bars[days[-1]]['c']/bars[days[0]]['o'] for s,bars in prices.items()}
    def net(s, cost):
        return gross[s]*(10000-cost)/(10000+cost)-1
    stocks = sorted(set(gross)-{'SPY'})
    returns = {s:net(s,bps) for s in gross}
    benchmark = returns['SPY']
    portfolio = fmean(returns[s] for s in stocks)
    return dict(returns=returns, basket=portfolio, excess=portfolio-benchmark,
                stress={str(cost):fmean(net(s,cost) for s in stocks)-benchmark for cost in (50,100)},
                wins=sum(returns[s]>benchmark for s in stocks))


def clients():
    cfg = Settings.from_env()
    auth = cfg.alpaca_api_key,cfg.alpaca_secret_key
    return AlpacaPaperBroker(*auth), AlpacaMarketData(*auth,feed='sip')


def register():
    mapping = {}
    for item in json.loads(Path('data/ownership_tickers.json').read_bytes()).values():
        mapping.setdefault(item['ticker'],set()).add(int(item['cik_str']))
    selected = basket(report(Path('.'))[2], mapping)
    broker, market = clients()
    calendar = broker.calendar('2026-12-18','2026-12-24')
    now = parse_timestamp(broker.clock()['timestamp'])
    if abs((now-utc_now()).total_seconds())>30 or now<parse_timestamp(CUTOFF):
        raise ValueError('Clock mismatch')
    plan = dict(first='2026-12-18',last='2026-12-24',sessions=5,feed='sip',orders=False,
                bps=10, start=START, cutoff=CUTOFF, issuers=selected,
                rule='Equal initial dollars per company, first adjusted open through final close. Predict basket beats SPY. Stress stocks at 50 and 100 bp per side against 10 bp SPY.')
    print(selected,evaluate(plan,calendar,DIRECTORY,market,now,funds=[*selected,'SPY'],score=score))

PIN = 'defce8ea7371356b633a9e21866619b3155dfd7aaf006be2869b4a45795b6b49'


def cycle():
    payload = json.loads((DIRECTORY/'registration.json').read_bytes())['payload']
    if digest(payload)!=PIN:
        raise ValueError('Unexpected Form 4 registration')
    plan = payload['plan']
    broker, market = clients()
    result = refresh_registered(Path('.'),broker,market,plan,NAME,PIN,
                                funds=[*plan['issuers'],'SPY'],score=score)
    if not result:
        raise ValueError('Missing registration')
    data = dict(result=result,checked=utc_now().isoformat())
    temp = DIRECTORY/'status.tmp'
    temp.write_text(json.dumps(dict(payload=data,sha=digest(data)),allow_nan=False))
    temp.replace(DIRECTORY/'status.report')
    print(data['checked'],result['status'],result['completed'],flush=True)
    return result['status']=='complete'


def latest(root):
    folder = root/DIRECTORY
    if not (folder/'status.report').exists():
        return None
    record = json.loads((folder/'status.report').read_bytes())
    data = record['payload']
    payload = json.loads((folder/'registration.json').read_bytes())['payload']
    if digest(data)!=record['sha'] or digest(payload)!=PIN or data['result']['registration']!=PIN:
        raise ValueError('Unexpected Form 4 report')
    return data, payload['plan']['issuers']


if __name__=='__main__':
    if '--watch' in sys.argv:
        while True:
            try:
                if cycle():
                    break
            except Exception as exc:
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(900)
    else:
        cycle()
