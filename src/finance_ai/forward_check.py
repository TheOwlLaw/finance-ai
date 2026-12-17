"""Read-only integration check on completed history, isolated from forward records."""
from datetime import timedelta
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from . import dollar_forward, leadership_forward
from .config import Settings
from .insider_experiment import daily_prices
from .leadership_forward import evaluate, stamp
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .timeutils import utc_now


def check(calendar, market, funds, score):
    first, last = calendar[0]['date'], calendar[-1]['date']
    finish = stamp(calendar[-1],'close')
    if finish+timedelta(minutes=16)>utc_now():
        raise ValueError('Use completed history only')
    plan = dict(first=first,last=last,sessions=len(calendar),orders=False,
                feed='sip',bps=10,id='historical-integration-check')
    dates = [row['date'] for row in calendar]
    with TemporaryDirectory() as tmp:
        def replay(now):
            return evaluate(plan,calendar,Path(tmp),market,now,funds=funds,score=score)
        replay(stamp(calendar[0],'open')-timedelta(seconds=1))
        opening = replay(stamp(calendar[0],'close')+timedelta(minutes=16))
        final = replay(finish+timedelta(minutes=16))
        if opening['completed']!=1 or final['completed']!=len(calendar) or replay(utc_now())!=final:
            raise ValueError('Unexpected session count or archive replay')
    references = {first:{},last:{}}
    for symbol in funds:
        bars = daily_prices(market.daily_bars(symbol,first,finish.isoformat()))
        if sorted(bars)!=dates:
            raise ValueError('Calendar mismatch for '+symbol)
        for result,end in [(opening,first),(final,last)]:
            expected = bars[end]['c']/bars[first]['o']*999/1001-1
            references[end][symbol] = expected
            if not isclose(expected,result['returns'][symbol],abs_tol=1e-10):
                raise ValueError('Single and batch returns disagree for '+symbol+' '+end)
    for result,end in [(opening,first),(final,last)]:
        ref = references[end]
        if 'DBC' in ref:
            if not isclose(result['excess'],ref['SPY']-ref['DBC'],abs_tol=1e-10):
                raise ValueError('Unexpected dollar comparison')
        else:
            for name,symbol in [('mix','RSP'),('control','SPY')]:
                if not isclose(result['returns'][name],(ref[symbol]+ref['QQQ'])/2,abs_tol=1e-10):
                    raise ValueError('Unexpected allocation return')
    return dict(first=first,last=last,sessions=len(calendar),verified=list(funds))


def main():
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    calendar = AlpacaPaperBroker(*auth).calendar('2026-09-01','2026-12-16')
    if len(calendar)<63 or calendar[-1]['date']!='2026-12-16':
        raise ValueError('Historical calendar incomplete')
    market = AlpacaMarketData(*auth,feed='sip')
    print(check(calendar[-21:],market,dollar_forward.FUNDS,dollar_forward.score),flush=True)
    print(check(calendar[-63:],market,leadership_forward.FUNDS,leadership_forward.measure),flush=True)


if __name__=='__main__':
    main()
