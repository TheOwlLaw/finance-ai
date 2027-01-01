"""Historical NASA announcement context, separate from forward scoring."""
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import median

from .config import Settings
from .insider_experiment import daily_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest


def context(days, prices, symbol):
    if len(days)!=254 or days!=sorted(set(days)):
        raise ValueError('Expected prior close, 252 controls and one event')
    rows = []
    for previous,day in zip(days,days[1:]):
        stock,spy = prices[symbol][day],prices['SPY'][day]
        gap = stock['o']/prices[symbol][previous]['c']-spy['o']/prices['SPY'][previous]['c']
        net = stock['c']/stock['o']*999/1001-spy['c']/spy['o']
        rows.append(dict(day=day,gap=gap,net=net))
    event = rows.pop()
    # The opening gap is available only at the open. Use it for attribution only.
    nearest = sorted(rows,key=lambda r:(abs(r['gap']-event['gap']),r['day']))[:20]
    def describe(group):
        return dict(n=len(group),median=median(r['net'] for r in group),
                    at_least=sum(r['net']>=event['net'] for r in group))
    return dict(event=event,prior=describe(rows),similar=describe(nearest),controls=nearest)


def main():
    directory = Path('research_runs/nasa-coverage-v1')
    source = max(directory.glob('review-*.json'),key=lambda p:p.stat().st_mtime_ns)
    review = json.loads(source.read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    market = AlpacaMarketData(*auth,feed='sip')
    broker = AlpacaPaperBroker(*auth)
    report = dict(review=digest(review),cases=[])
    for call in review['calls']:
        if 'session' not in call:
            continue
        end = date.fromisoformat(call['session'])
        symbol = call['symbol']
        calendar = broker.calendar((end-timedelta(days=400)).isoformat(),end.isoformat())
        days = [row['date'] for row in calendar[-254:]]
        if days[-1]!=call['session']:
            raise ValueError('Missing event day')
        raw = market.daily_bars_batch([symbol,'SPY'],days[0],end.isoformat()+'T23:00:00Z')
        prices = {s:daily_prices(rows) for s,rows in raw.items()}
        result = context(days,prices,symbol)
        if abs(result['event']['net']-call['excess'])>1e-9:
            raise ValueError('Original event prices need review')
        report['cases'].append(dict(id=call['id'],symbol=symbol,inputs=digest(raw),**result))
        print(symbol,days[-1],result['event'],result['prior'],result['similar'])
    path = directory/('controls-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
