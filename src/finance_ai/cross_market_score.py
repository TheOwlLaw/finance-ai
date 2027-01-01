"""Score a saved challenger forecast only after 21 completed regular sessions."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys

from .config import Settings
from .cross_market import forecast
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest, normalize_bars
from .timeutils import parse_timestamp


def score(saved, calendar, observed, market):
    p = saved['payload']
    opening = parse_timestamp(p['next_open'])
    if digest(p)!=saved['sha'] or parse_timestamp(p['observed'])>=opening:
        raise ValueError('Changed or late forecast')
    result = forecast(p['plan'],p['strategy'],p['days'],p['bars'])
    if result != p['result']:
        raise ValueError('Forecast did not reproduce')
    if not calendar or datetime.fromisoformat(calendar[0]['date']+'T'+calendar[0]['open']).replace(tzinfo=NY)!=opening:
        raise ValueError('Entry calendar mismatch')
    cutoff = observed-timedelta(minutes=16)
    sessions = [r['date'] for r in calendar if datetime.fromisoformat(
        r['date']+'T'+r['close']).replace(tzinfo=NY)<=cutoff][:21]
    if len(sessions)<21:
        return dict(status='pending',completed=len(sessions))
    legs = dict(challenger=result['target'],momentum=result['original'],benchmark='SPY')
    symbols = sorted(set(legs.values())-{None})
    end = min(cutoff,datetime.fromisoformat(sessions[-1]+'T23:59:59').replace(tzinfo=NY))
    raw = {s:market.daily_bars(s,sessions[0],end.isoformat()) for s in symbols}
    dates,bars = normalize_bars(raw,symbols,'SPY')
    if dates!=sessions:
        raise ValueError('Incomplete benchmark calendar')
    returns = {leg:bars[s][sessions[-1]]['c']*.999/(bars[s][sessions[0]]['o']*1.001)-1
               if s else 0 for leg,s in legs.items()}
    return dict(status='measured',first=sessions[0],last=sessions[-1],returns=returns,
                excess=returns['challenger']-returns['benchmark'],price_hash=digest(raw))


def main():
    saved = json.loads(Path(sys.argv[1]).read_text())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    opening = parse_timestamp(saved['payload']['next_open']).astimezone(NY)
    calendar = broker.calendar(opening.date().isoformat(),(opening.date()+timedelta(days=50)).isoformat())
    print(score(saved,calendar,parse_timestamp(broker.clock()['timestamp']),AlpacaMarketData(*auth,'sip')))


if __name__=='__main__':
    main()
