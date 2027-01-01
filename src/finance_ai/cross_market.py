"""Independent prospective forecasts. No order submission or trial ledger writes."""
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
from statistics import fmean, median, stdev

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, choose_target, digest, normalize_bars
from .timeutils import parse_timestamp, utc_now


def features(closes, volumes):
    if len(closes)<127 or len(volumes)<21 or any(not math.isfinite(v) or v<=0 for v in volumes[-21:]):
        raise ValueError('Incomplete daily history')
    vol = stdev(closes[i]/closes[i-1]-1 for i in range(-21,0))
    returns = {str(h):closes[-1]/closes[-1-h]-1 for h in (5,21,63,126)}
    above = closes[-1] > fmean(closes[-50:])
    score = fmean(returns[str(h)]/(vol*math.sqrt(h)) for h in (21,63,126)) if vol else 0
    return dict(returns=returns, above50=above, annual_vol=vol*math.sqrt(252),
                relative_volume=volumes[-1]/median(volumes[-21:-1]), score=score,
                eligible=above and min(returns['21'],returns['63'],score)>0)


def select_target(symbols, stats):
    eligible = [s for s in symbols if stats[s]['eligible']]
    return min(eligible, key=lambda s: (-stats[s]['score'], s), default=None)


def forecast(plan, strategy, days, dataset):
    symbols = plan['symbols']+plan['sectors']+plan['context']
    _, bars = normalize_bars(dataset,symbols,'SPY')
    history, stats = {}, {}
    for s in symbols:
        volume = {parse_timestamp(b['t']).astimezone(NY).date().isoformat():float(b['v']) for b in dataset[s]}
        history[s] = [bars[s][d]['c'] for d in days]
        stats[s] = features(history[s],[volume[d] for d in days])
    return dict(day=days[-1],target=select_target(plan['symbols'], stats),
                original=choose_target(history,strategy),above50=sum(stats[s]['above50'] for s in plan['sectors']),
                credit_ratio_21=(1+stats['HYG']['returns']['21'])/(1+stats['LQD']['returns']['21'])-1,
                stats=stats)


def main():
    plan = json.loads(Path('config/cross_market_shadow_v1.json').read_text())
    strategy = json.loads(Path('config/paper_trial_v1.json').read_text(encoding='utf8'))['strategy']
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    market = AlpacaMarketData(*auth,'sip')
    _, saved = capture(plan,strategy,broker,market,Path('research_runs'))
    payload = saved['payload']
    r = payload['result']
    print(saved['sha'],payload['observed'],r['day'],r['target'],r['original'],r['above50'],r['credit_ratio_21'])
    for s in plan['symbols']+plan['context']:
        f = r['stats'][s]
        print(s,*[round(f['returns'][str(h)]*100,2) for h in (5,21,63,126)],
              round(f['relative_volume'],2),round(f['score'],2),f['eligible'])


def capture(plan, strategy, broker, market, root):
    clock = broker.clock()
    now = parse_timestamp(clock['timestamp']).astimezone(NY)
    cutoff = now-timedelta(minutes=16)
    opening = parse_timestamp(clock['next_open'])
    if clock['is_open'] or opening<=now:
        raise ValueError('Requires a closed market before the next open')
    start = (now.date()-timedelta(days=260)).isoformat()
    calendar = broker.calendar(start,now.date().isoformat())
    calendar = [r for r in calendar if r['date'] < opening.astimezone(NY).date().isoformat()]
    days = [r['date'] for r in calendar]
    if datetime.fromisoformat(days[-1]+'T'+calendar[-1]['close']).replace(tzinfo=NY)>cutoff:
        raise ValueError('Wait for close settlement')
    directory = root/plan['id']
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/(days[-1]+'.json')
    if not path.exists():
        dataset = {s:market.daily_bars(s,start,cutoff.isoformat())
                   for s in plan['symbols']+plan['sectors']+plan['context']}
        result = forecast(plan,strategy,days,dataset)
        observed = utc_now()
        if observed>=opening or observed<now-timedelta(seconds=30):
            raise ValueError('Missed window or clock mismatch')
        payload = dict(result=result,plan=plan,strategy=strategy,days=days,bars=dataset,
                       observed=observed.isoformat(),next_open=opening.isoformat())
        with path.open('x') as stream:
            json.dump(dict(payload=payload,sha=digest(payload)),stream,allow_nan=False)
    saved = json.loads(path.read_text())
    payload = saved['payload']
    if digest(payload)!=saved['sha'] or payload['plan']!=plan or payload['strategy']!=strategy:
        raise ValueError('Archive or rule changed')
    if payload['result']['day'] != days[-1] or parse_timestamp(payload['next_open']) != opening:
        raise ValueError('Archive calendar mismatch')
    return path, saved


if __name__=='__main__':
    main()
