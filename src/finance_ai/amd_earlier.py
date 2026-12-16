"""Earlier AMD same-quarter replication. Freeze matches before requesting market data."""
import json
from pathlib import Path
import re
from statistics import fmean
from bisect import bisect_right

from .config import Settings
from .guidance_experiment import collect_corpus, cache_calendar, cache_prices
from .guidance_backtest import event_outcome
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .revenue_surprise import extract
from .strategy_experiment import digest


def historical_release(text):
    text = ' '.join(text.split()).replace('Quarter and Annual', 'Quarter and Full Year')
    text = re.sub(r'For the (\w+) quarter (20\d\d), AMD expects', r'For the \1 quarter of \2, AMD expects', text)
    # In Q4 releases the first dollar amount can describe a full year.
    if 'Fourth Quarter and Full Year' in text[:500]:
        match = re.search(r'Fourth Quarter and Full Year (20\d\d) Financial Results', text)
        if match:
            quarterly = re.search(r'(?:revenue for the fourth quarter of |For the fourth quarter of )'
                                  + match[1] + r'(?: of|, the Company reported revenue of) \$', text, re.I)
            if quarterly:
                text = text[:match.end()] + ' ' + text[quarterly.start():]
    return extract('AMD', text)


def pair(docs):
    audit, prior = [], None
    for doc in sorted(docs, key=lambda d: (d['filed_on'], d['accession'])):
        row = dict(accession=doc['accession'], filed_on=doc['filed_on'], symbol='AMD',
                   period=doc['filed_on'][:4], hashes=sorted(e['content_hash'] for e in doc['exhibits']))
        audit.append(row)
        values = {historical_release(e['text_content']) for e in doc['exhibits']} - {None}
        if len(values) != 1:
            row['status'] = 'unresolved'
            prior = None
            continue
        q, actual, target, upper = values.pop()
        row.update(quarter=q, actual=actual, target=target, upper=str(upper), status='unpaired')
        if prior and prior['target'] == q == prior['quarter'] + 1 and prior['filed_on'] < row['filed_on']:
            row.update(previous=prior['accession'], status='beat' if actual > ceiling else 'control')
        prior, ceiling = row, upper
    return audit


def main():
    plan = json.loads(Path('config/amd_revenue_earlier_v1.json').read_text())
    directory = Path('research_runs') / plan['id']
    directory.mkdir(exist_ok=True)
    s = Settings.from_env()
    docs, _, complete, _ = collect_corpus(plan, directory, s.user_agent, lambda _: None)
    audit = pair(docs)
    freeze = directory / 'pairs.json'
    payload = dict(plan_hash=digest(plan), audit=audit, complete=complete)
    if not freeze.exists():
        with freeze.open('x') as stream:
            json.dump(payload, stream, indent=2)
    if json.loads(freeze.read_text()) != payload or not complete:
        raise ValueError('Corpus incomplete or changed')
    print([(r['filed_on'],r['status']) for r in audit], flush=True)
    auth = (s.alpaca_api_key, s.alpaca_secret_key)
    days = cache_calendar(directory, plan, AlpacaPaperBroker(*auth).calendar)
    prices, errors = cache_prices(directory/'prices', plan, AlpacaMarketData(*auth, 'sip'), lambda _: None)
    if errors or any(set(p) != set(days) for p in prices.values()):
        raise ValueError('Price coverage failure')
    events = []
    for row in audit:
        if 'previous' in row and '2019' <= row['period'] <= '2023':
            i = bisect_right(days, row['filed_on']) + 1
            events.append(dict(row, entry_session=days[i], primary_exit_session=days[i+plan['holding_sessions']-1]))
    beats = [e for e in events if e['status']=='beat']
    passed = len(events)==20 and len(beats)>=5 and len({e['period'] for e in beats})>=3
    results = {}
    for cost in plan['cost_bps']:
        rows = [dict(event_outcome(e, prices['AMD'], prices['SPY'], cost), group=e['status']) for e in events]
        results[str(cost)] = rows
        wins, controls = [[r['excess_return'] for r in rows if r['group']==group] for group in ('beat','control')]
        print(cost, wins, len(controls), fmean(controls) if controls else None)
        passed &= bool(len(wins)>1 and controls and fmean(wins)>max(0,fmean(controls)) and fmean(sorted(wins)[:-1])>0)
    report = dict(pairs_hash=digest(payload), results=results, passed=passed, prices_hash=digest(prices))
    path = directory / f'result-{digest(report)[:16]}.json'
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2)
    print(path, passed)


if __name__ == '__main__':
    main()
