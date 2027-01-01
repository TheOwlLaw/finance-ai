"""Delayed intraday sensitivity, independent of frozen signals and orders."""
from datetime import datetime, timedelta
from pathlib import Path
from statistics import fmean
import json
import math

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, choose_target, normalize_bars
from .timeutils import parse_timestamp


def common_mark(rows, symbols, cutoff, opening):
    data = {}
    for symbol in symbols:
        prices = {}
        for bar in rows[symbol]:
            t = parse_timestamp(bar['t'])
            if t is None or t.second or t.microsecond or t in prices:
                raise ValueError('Bad minute timestamp')
            if t < opening or t + timedelta(minutes=1) > cutoff:
                continue
            price = float(bar['c'])
            if not math.isfinite(price) or price <= 0 or not float(bar['v']) > 0:
                raise ValueError('Bad minute trade')
            prices[t] = price
        data[symbol] = prices
    stamp = max(set.intersection(*(set(x) for x in data.values())), default=None)
    if stamp is None or cutoff-stamp > timedelta(minutes=5):
        raise ValueError('No recent common minute')
    return stamp, {s:data[s][stamp] for s in symbols}


def sensitivity(history, strategy):
    if strategy['kind']!='momentum':
        raise ValueError('Expected momentum strategy')
    scores = {}
    for s in strategy['symbols']:
        closes = history[s]
        scores[s] = closes[-1]/closes[-1-strategy['lookback']]-1
    target = choose_target(history, strategy)
    floor = max([0.0]+[v for k,v in scores.items() if k!=target])
    # Hold yesterday's close fixed while the oldest session rolls off.
    breakdown = None
    if target:
        closes = history[target]
        back = strategy['lookback']
        previous = closes[-2]/closes[-back-2]-1
        flat = closes[-2]/closes[-back-1]-1
        breakdown = dict(previous=previous, roll_effect=flat-previous,
                         price_effect=scores[target]-flat)
    return dict(target=target, breakdown=breakdown, positive=sum(x>0 for x in scores.values()),
                move_to_boundary=(1+floor)/(1+scores[target])-1 if target else None,
                returns=scores)


def snapshot(broker, market, plan, strategy):
    clock = broker.clock()
    if not clock['is_open'] or market.feed!='sip':
        raise ValueError('Open session and SIP required')
    now = parse_timestamp(clock['timestamp']).astimezone(NY)
    cutoff = now.replace(second=0,microsecond=0)-timedelta(minutes=16)
    today = now.date().isoformat()
    calendar = broker.calendar((now.date()-timedelta(days=260)).isoformat(),today)
    if calendar[-1]['date']!=today or len(calendar)<128:
        raise ValueError('Incomplete calendar')
    opening = datetime.fromisoformat(today+'T'+calendar[-1]['open']).replace(tzinfo=NY)
    if cutoff <= opening:
        raise ValueError('No delayed regular session minute yet')
    days = [r['date'] for r in calendar[-128:-1]]
    symbols = plan['symbols']+plan['sectors']+plan['context']
    daily = market.daily_bars_batch(symbols,days[0],opening.replace(hour=0,minute=0).isoformat())
    _, prices = normalize_bars(daily,symbols,'SPY')
    minutes = market.adjusted_minutes_batch(symbols,max(opening,cutoff-timedelta(minutes=5)).isoformat(),
                                            (cutoff-timedelta(seconds=1)).isoformat())
    stamp, marks = common_mark(minutes,symbols,cutoff,opening)
    history = {s:[prices[s][d]['c'] for d in days] for s in symbols}
    previous = choose_target(history,strategy)
    for s in symbols:
        history[s].append(marks[s])
    result = sensitivity(history,strategy)
    result.update(previous=previous, minute_start=stamp.astimezone(NY).isoformat(),
                  above50=sum(history[s][-1]>fmean(history[s][-50:]) for s in plan['sectors']),
                  day_returns={s:marks[s]/history[s][-2]-1 for s in symbols})
    return result


if __name__ == '__main__':
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    plan = json.loads(Path('config/cross_market_shadow_v1.json').read_bytes())
    strategy = json.loads(Path('config/paper_trial_v1.json').read_bytes())['strategy']
    print(json.dumps(snapshot(AlpacaPaperBroker(*auth),AlpacaMarketData(*auth,'sip'),plan,strategy),indent=2))
