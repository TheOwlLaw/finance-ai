"""Read-only DBC versus SPY diagnostic on archived BLS publication dates."""
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
from statistics import median, fmean

from .breadth_credit import load_panel
from .config import Settings
from .providers.feeds import fetch_bytes
from .strategy_experiment import digest

URL = 'https://www.bls.gov/bls/news-release/ximpim.htm'


def dates(html):
    return sorted({datetime.strptime(s.decode(), '%m%d%Y').date().isoformat()
                   for s in re.findall(rb'ximpim_([0-9]{8})\.htm',html)})


def moves(day, previous, prices):
    def returns(symbol):
        bar = prices[symbol][day]
        return bar['o']/prices[symbol][previous]['c']-1, bar['c']/bar['o']-1
    a,b = returns('DBC'),returns('SPY')
    return dict(gap=a[0]-b[0], intraday=a[1]-b[1], net=(1+a[1])*.999/1.001-(1+b[1]))


def sample(releases, days, prices):
    previous = dict(zip(days[1:],days))
    result = []
    for day in sorted(set(releases)):
        if day not in previous:
            continue
        controls = [(date.fromisoformat(day)-timedelta(weeks=n)).isoformat() for n in range(1,5)]
        controls = [d for d in controls if d in previous and d not in releases]
        if len(controls)<3:
            continue
        event = moves(day,previous[day],prices)
        baseline = [moves(d,previous[d],prices) for d in controls]
        result.append(dict(day=day,controls=controls,**event,
                           net_difference=event['net']-fmean(r['net'] for r in baseline),
                           gap_difference=abs(event['gap'])-median(abs(r['gap']) for r in baseline),
                           intraday_difference=abs(event['intraday'])-median(abs(r['intraday']) for r in baseline)))
    return result


def summary(rows):
    if not rows:
        return dict(n=0)
    return dict(n=len(rows),wins=sum(r['net']>0 for r in rows),
                mean_paired_pp=100*fmean(r['net_difference'] for r in rows),
                mean_net_pp=100*fmean(r['net'] for r in rows),
                **{k:100*median(r[k] for r in rows) for k in ('gap_difference','intraday_difference','net')})


def main():
    directory,_,_,_,days,prices,raw = load_panel()
    path = Path('research_runs/ximpim.html')
    if not path.exists():
        path.write_bytes(fetch_bytes(URL,Settings.from_env().user_agent))
    html = path.read_bytes()
    releases = dates(html)
    if not releases:
        raise ValueError('no BLS release dates found')
    rows = sample(releases,days,prices)
    report = dict(source=URL,source_hash=hashlib.sha256(html).hexdigest(),panel=digest(raw),
                  rows=rows,rule='bls-import-price-dbc-v1')
    dest = directory/f'import-price-{digest(report)[:16]}.json'
    dest.write_text(json.dumps(report,indent=2,allow_nan=False))
    print(dest,rows[0]['day'],rows[-1]['day'],sum(days[0]<=d<=days[-1] for d in releases))
    for group in (rows,[r for r in rows if r['day']<'2023'],[r for r in rows if r['day']>='2023']):
        print(summary(group))


if __name__ == '__main__':
    main()
