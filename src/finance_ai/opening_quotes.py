"""Read-only opening quote replay. No calls to order or account endpoints."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

from .config import Settings
from .paper_trial import ProspectivePaperTrial, TrialGateError
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now


def quotes(market, symbol, start, end):
    query = dict(feed='iex',start=start.isoformat(),end=end.isoformat(),limit=10000,sort='asc')
    tokens = set()
    while True:
        page = market._get('/v2/stocks/'+symbol+'/quotes?'+urlencode(query))
        yield from page['quotes'] or []
        token = page.get('next_page_token')
        if not token:
            return
        if token in tokens or len(tokens)>=99:
            raise ValueError('Incomplete quote pagination')
        tokens.add(token)
        query['page_token'] = token


def sample(rows, times, symbol, plan):
    result = []
    previous = None
    count = 0
    market = SimpleNamespace(latest_quote=lambda _: previous)
    trial = SimpleNamespace(plan=plan,market=market,_clock_time=lambda now:now)
    for row in rows:
        stamp = parse_timestamp(row['t'])
        if stamp is None or (previous and stamp < previous[2]):
            raise ValueError('Unexpected quote timestamp')
        # Strictly before the sample to avoid rounding nanoseconds into the past.
        while len(result)<len(times) and times[len(result)]<=stamp:
            result.append(previous)
        previous = (float(row['bp']),float(row['ap']),stamp)
        count += 1
    result.extend([previous]*(len(times)-len(result)))
    statuses = []
    for now,previous in zip(times,result):
        if previous is None:
            statuses.append('missing')
            continue
        try:
            ProspectivePaperTrial._validated_quote(trial,symbol,now)
            statuses.append('ok')
        except TrialGateError as exc:
            statuses.append('spread' if 'spread' in str(exc) else 'invalid_or_stale')
    return dict(count=count, status=statuses, observations=[
        [v[0],v[1],v[2].isoformat()] if v else None for v in result])


def paired(left, right, lag=5):
    if len(left)!=len(right) or not 0<lag<len(left):
        raise ValueError('Invalid sample grid')
    good = [a==b=='ok' for a,b in zip(left,right)]
    repeats = [a and b for a,b in zip(good,good[lag:])]
    return dict(samples=len(good),both=sum(good),repeat_samples=len(repeats),
                initial_passes=sum(good[:-lag]),both_twice=sum(repeats))


def delayed_buys(legs, lag=5, budget_bps=10):
    """Ask at recheck relative to initial midpoint, only for valid pairs."""
    from statistics import median
    from math import ceil
    left,right = (legs[s]['status'] for s in ('DBC','SPY'))
    stats = paired(left,right,lag)
    indices = [i for i in range(len(left)-lag)
               if left[i]==right[i]==left[i+lag]==right[i+lag]=='ok']
    costs = {}
    for symbol in ('DBC','SPY'):
        obs = legs[symbol]['observations']
        if len(obs)!=len(left):
            raise ValueError('Misaligned quote observations')
        values = sorted(10000*(2*obs[i+lag][1]/(obs[i][0]+obs[i][1])-1)
                        for i in indices)
        costs[symbol] = dict(over=sum(v>budget_bps+1e-9 for v in values),
                             median=round(median(values),3) if values else None,
                             p95=round(values[ceil(.95*len(values))-1],3) if values else None)
    return dict(valid=stats['both_twice'],budget_bps=budget_bps,cost_bps=costs)


def relative_entry_delay(legs, delays=(60, 300), lag=5):
    """Change in DBC/SPY ask ratio versus the first passing recheck, in bp."""
    left, right = (legs[s] for s in ('DBC', 'SPY'))
    size = len(left['status'])
    if any(len(leg[k]) != size for leg in (left, right) for k in ('status', 'observations')):
        raise ValueError('Misaligned quote observations')
    if not 0 < lag < size or any(d < 0 for d in delays):
        raise ValueError('Invalid timing grid')

    def entry(start):
        for i in range(start, size - lag):
            if all(leg['status'][j] == 'ok' for leg in (left, right) for j in (i, i + lag)):
                j = i + lag
                return j, left['observations'][j][1] / right['observations'][j][1]
        return None

    base = entry(0)
    results = {}
    for delay in delays:
        later = entry(delay)
        results[delay] = None if later is None else dict(
            second=later[0], change_bps=round(10000 * (later[1] / base[1] - 1), 3))
    return dict(first_second=base[0] if base else None, delays=results)


def require_elapsed(end, now):
    if now < end + timedelta(minutes=16):
        raise ValueError('Wait for the completed opening window and data delay')


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through',type=datetime.fromisoformat,default='2026-12-15')
    last = parser.parse_args().through.date()
    if last>utc_now().astimezone(NY).date():
        raise ValueError('Future session')

    plan = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    market = AlpacaMarketData(*auth,'iex')
    calendar = AlpacaPaperBroker(*auth).calendar((last-timedelta(days=15)).isoformat(),last.isoformat())[-5:]
    if len(calendar)!=5 or calendar[-1]['date']!=last.isoformat():
        raise ValueError('Incomplete calendar')
    report = dict(plan=digest(plan),feed='iex',lag=5,days={})
    for row in calendar:
        opening = datetime.fromisoformat(row['date']+'T'+row['open']).replace(tzinfo=NY)
        first = opening+timedelta(minutes=plan['entry_window_start_minutes_after_open'])
        end = opening+timedelta(minutes=plan['entry_window_end_minutes_after_open'])
        require_elapsed(end, utc_now())
        times = [first+timedelta(seconds=i) for i in range(int((end-first).total_seconds()))]
        start = first-timedelta(seconds=plan['max_quote_age_seconds'])
        legs = {s:sample(quotes(market,s,start,end),times,s,plan) for s in ('DBC','SPY')}
        stats = paired(legs['DBC']['status'],legs['SPY']['status'])
        report['days'][row['date']] = dict(first=first.isoformat(),legs=legs,stats=stats,delayed=delayed_buys(legs))
        print(row['date'],stats['both'],relative_entry_delay(legs),report['days'][row['date']]['delayed'],flush=True)
    path = Path('research_runs')/('opening-quotes-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as f:
            json.dump(report,f,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
