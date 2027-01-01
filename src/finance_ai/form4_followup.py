"""Check later Form 4 matches against the same five prior quote windows."""
from datetime import timedelta
import json
from pathlib import Path
from time import sleep

from .form4_forward import CUTOFF, DIRECTORY, PIN, clients
from .form4_intake import LINK, report, ROOT
from .form4_liquidity import read, sample, summary
from .leadership_forward import stamp
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

DEST = Path('research_runs/form4-followup')
END = '2026-12-17T22:30:00Z'


def group(rows, mapping):
    companies = {}
    for row in rows:
        if not parse_timestamp(CUTOFF)<parse_timestamp(row['Screened UTC'])<=parse_timestamp(END):
            continue
        symbol = row['Symbol']
        link = LINK.fullmatch(row['SEC'])
        if not link or mapping.get(symbol)!={int(link[1])} or symbol=='SPY':
            raise ValueError('Ambiguous security')
        companies.setdefault(symbol,set()).add(link[2])
    return {s:sorted(ids) for s,ids in sorted(companies.items())}


def metrics(data):
    rows = summary(data)
    for row in rows:
        filings = data['filings'][row['Symbol']]
        row['Filings'] = len(filings)
        row['Distinct known owners'] = len({f['owner'] for f in filings if f['owner']})
        row['Reported dollars'] = round(sum(float(f['value']) for f in filings),2)
        row['Paired passes'] = paired(data['days'],row['Symbol'])
    return rows


def paired(days, symbol):
    from .form4_liquidity import inspect
    return sum(all(inspect(point[s],point['SPY'])[1] for s in (symbol,'SPY')
                   for point in (d['Entry'],d['Exit'])) for d in days.values())


def archived(root):
    path = root/DEST/'review.json'
    if not path.exists():
        return []
    record = json.loads(path.read_bytes())
    data = record['payload']
    if record['sha']!=digest(data) or record['sha']!='7cc098c45daed6d23264fd67eeb5924ebf8768fd226dfe20e6df72e4dad5da98':
        raise ValueError('Unexpected screening archive')
    return metrics(data)


def main():
    prior = read(Path('.'),'prior.json')
    record = json.loads((DIRECTORY/'registration.json').read_bytes())
    if digest(record['payload'])!=PIN:
        raise ValueError('Unexpected calendar')
    opening = stamp(record['payload']['calendar'][0],'open')
    if not parse_timestamp(END)<=utc_now()<opening:
        raise ValueError('Outside review window')
    mapping = {}
    for item in json.loads(Path('data/ownership_tickers.json').read_bytes()).values():
        mapping.setdefault(item['ticker'],set()).add(int(item['cik_str']))
    companies = group(report(Path('.'))[2],mapping)
    broker, market = clients()
    calendar = broker.calendar(min(prior['days']),max(prior['days']))
    if [r['date'] for r in calendar]!=sorted(prior['days']) or len(calendar)!=5:
        raise ValueError('Prior sessions differ')
    assets, filings, days = {}, {}, {}
    for s, ids in companies.items():
        asset = broker.asset(s)
        if asset['symbol']!=s:
            raise ValueError('Unexpected security')
        assets[s] = {k:asset[k] for k in ('tradable','fractionable')}
        filings[s] = []
        for key in ids:
            item = json.loads((ROOT/(key+'.json')).read_bytes())
            if digest(item['payload'])!=item['sha'] or item['payload']['result']['symbol']!=s:
                raise ValueError('Changed filing')
            filings[s].append(dict(accession=key,owner=item['payload']['result'].get('owner'),
                                   value=item['payload']['value'],sha=item['sha']))
    for day in calendar:
        pair = days[day['date']] = {}
        for label,when in [('Entry',stamp(day,'open')+timedelta(minutes=5)),
                           ('Exit',stamp(day,'close')-timedelta(seconds=5))]:
            pair[label] = sample(market,when,companies)
            pair[label]['SPY'] = prior['days'][day['date']][label]['SPY']
        print(day['date'],flush=True)
        sleep(1)
    checked = utc_now()
    if checked>=opening:
        raise ValueError('Late review')
    data = dict(checked=checked.isoformat(),days=days,assets=assets,filings=filings)
    DEST.mkdir(exist_ok=True,parents=True)
    with (DEST/'review.json').open('x') as f:
        json.dump(dict(payload=data,sha=digest(data)),f,allow_nan=False)
    for row in metrics(data):
        print(row)


if __name__=='__main__':
    main()
