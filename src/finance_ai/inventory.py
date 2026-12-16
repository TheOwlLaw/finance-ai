"""Read-only weekly inventory context, independent of paper order gates."""
from datetime import date, datetime, timedelta
import json
import math
from statistics import median
from time import monotonic

from .providers.feeds import fetch_bytes
from .strategy_experiment import digest, NY
from .timeutils import utc_now, parse_timestamp

URL = 'https://ir.eia.gov/wpsr/psw00.json'


def summarize(payload, observed):
    meta = payload['metadata']
    series = payload['data']['U.S.']
    if series['sourcekey'] != 'WCESTUS1' or series['units'] != 'thousand barrels':
        raise ValueError('Unexpected EIA series')
    released = datetime.strptime(meta['release_date']+' '+meta['release_time'],
                                 '%Y-%m-%d %I:%M %p').replace(tzinfo=NY)
    end = date.fromisoformat(meta['time_period']['end_date'])
    if released > observed or not 0 < (released.date()-end).days <= 14:
        raise ValueError('Inconsistent EIA release date')
    values = {}
    for row in series['time_series']:
        day = date.fromisoformat(row['date'])
        if day in values or day > end:
            raise ValueError('Invalid EIA observation date')
        v = row['value']
        values[day] = v if (row['suppression_flag'] is None and isinstance(v,(int,float))
                            and math.isfinite(v) and v>0) else None

    def change(day):
        before = day-timedelta(days=7)
        if not values.get(day) or not values.get(before):
            raise ValueError('Missing or suppressed weekly inventory')
        return (values[day]-values[before])/1000

    # Closest weekly observation to the same season, including leap years.
    comparison = []
    for i in range(1,6):
        center = end-timedelta(days=round(365.2425*i))
        matches = [d for d in values if abs((center-d).days)<=3]
        if len(matches)!=1:
            raise ValueError('Incomplete seasonal history')
        comparison.append(change(matches[0]))
    seasonal = median(comparison)
    delta = change(end)
    return dict(week=end.isoformat(),released=released.isoformat(),stocks=values[end]/1000,
                change=delta,seasonal=seasonal,deviation=delta-seasonal,prior_changes=comparison)


class InventoryRefresh:
    def __init__(self, root, user_agent, study=None):
        self.study = study
        self.folder = root/'research_runs'/'eia-inventory-v1'
        self.user_agent = user_agent
        self.next_check = 0
        self.latest = None

    def __call__(self):
        if monotonic()<self.next_check:
            return self.latest
        self.next_check = monotonic()+300
        self.latest = dict(status='unavailable')
        payload = json.loads(fetch_bytes(URL,self.user_agent,timeout=5,attempts=1,accept='application/json'))
        now = utc_now()
        stats = summarize(payload,now)
        self.folder.mkdir(parents=True,exist_ok=True)
        path = self.folder/(stats['week']+'.json')
        if not path.exists():
            data = dict(observed=now.isoformat(),url=URL,payload=payload)
            with path.open('x',encoding='utf8') as f:
                json.dump(dict(data=data,sha=digest(data)),f,allow_nan=False)
        record = json.loads(path.read_bytes())
        data = record['data']
        if digest(data)!=record['sha'] or data['url']!=URL or parse_timestamp(data['observed'])>now:
            raise ValueError('Unverified first observation')
        first = summarize(data['payload'],parse_timestamp(data['observed']))
        if first['week']!=stats['week']:
            raise ValueError('Week mismatch')
        age = now-parse_timestamp(stats['released'])
        self.latest = dict(stats,status='stale' if age>timedelta(days=9) else 'observed',
                           first_seen=data['observed'],checked=now.isoformat(),revised=first!=stats)
        if self.study:
            try:
                self.latest['study'] = self.study(now)
            except Exception as exc:
                self.latest['study'] = dict(status='review_required',error=type(exc).__name__)
        return self.latest
