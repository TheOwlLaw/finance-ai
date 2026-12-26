"""Exploratory cluster study. No broker or order interface."""
from datetime import date
import json
from pathlib import Path
from statistics import mean, median
import time

from .config import Settings
from .insider_experiment import evaluate_disclosure
from .providers.alpaca_data import AlpacaMarketData
from .providers.sec_insiders import parse_quarter


PLACEHOLDERS = {'NONE', 'N.A.', 'N.A', 'NA', 'NULL'}


def clusters(rows):
    recent, last, seen = {}, {}, {}
    for row in sorted(rows, key=lambda r: (r['filing_date'], r['accession'])):
        if row['symbol'] in PLACEHOLDERS:
            continue
        key = row['issuer_cik']
        owner = int(row['owner_cik'] or '0')
        if owner <= 0:
            continue
        identity = (key, owner, row['symbol'], row['filing_date'], row['purchase_notional_usd'])
        if seen.setdefault(row['accession'], identity) != identity:
            raise ValueError('conflicting accession')
        day = date.fromisoformat(row['filing_date'])
        buyers = recent.setdefault((key, row['symbol']), {})
        buyers[owner] = (day, row['accession'])
        if key in last and (day - last[key]).days < 30:
            continue
        matches = sorted(acc for when, acc in buyers.values() if (day - when).days <= 7)
        if len(matches) >= 2:
            last[key] = day
            yield dict(row, supporting_accessions=matches)


def sensitivity(group):
    measured = [r for r in group if r['status'] == 'evaluated']
    if not measured:
        return {}
    values = sorted(r['excess_return'] for r in measured)
    by_issuer = {}
    for row in measured:
        by_issuer.setdefault(row['issuer_cik'], []).append(row['excess_return'])
    stressed = [r['excess_return'] if r['status'] == 'evaluated'
                else -1 - r['benchmark_return'] for r in group if r['status'] != 'not_mature']
    cut = (len(values) + 99) // 100
    return dict(without_top_percent=mean(values[:-cut]) if len(values) > cut else None,
                issuer_weighted=mean(map(mean, by_issuer.values())),
                missing_as_loss=mean(stressed))


def identity_check(group, identities):
    # Retrospective data-quality diagnostic only. Future symbol collisions
    # must never decide whether an earlier observation enters the screen.
    clean = [r['excess_return'] for r in group if r['status'] == 'evaluated'
             and len(identities[r['symbol']]) == 1]
    return dict(single_issuer_count=len(clean), single_issuer_mean=mean(clean) if clean else None)


def study(rows, client):
    rows = list(rows)
    events = list(clusters(rows))
    identities = {}
    for row in rows:
        identities.setdefault(row['symbol'], set()).add(row['issuer_cik'])
    prices = {}
    for symbol in sorted({'SPY'} | {r['symbol'] for r in events}):
        prices[symbol] = client.daily_bars(symbol, '2022-12-20', '2026-12-12')
        time.sleep(.4)
    results = []
    for cost in (10, 30):
        outcomes = [dict(evaluate_disclosure(
            r, prices[r['symbol']], prices['SPY'], 20, cost, '2026-12-12'),
            supporting_accessions=r['supporting_accessions']) for r in events]
        for start, end in [('2023', '2024'), ('2024', '2027')]:
            group = [r for r in outcomes if start <= r['filing_date'] < end]
            values = [r['excess_return'] for r in group if r['status'] == 'evaluated']
            stats = dict(start=start, bps=cost, signals=len(group), priced=len(values),
                         issuers=len({r['issuer_cik'] for r in group}))
            if values:
                stats.update(avg=mean(values), median=median(values),
                             wins=sum(v > 0 for v in values))
            stats.update(sensitivity(group))
            stats.update(identity_check(group, identities))
            print(stats, flush=True)
            results.append(dict(stats, outcomes=group))
    Path('research_runs/cluster-v1/results.json').write_text(json.dumps(results, indent=2))


def main():
    policy = json.loads(Path('config/insider_experiment_v1.json').read_text())
    policy.update(sample_hash_modulus=1, minimum_disclosed_purchase_usd=100000)
    directory = Path('research_runs/cluster-v1')
    directory.mkdir(exist_ok=True, parents=True)
    rows = []
    for quarter in policy['quarters']:
        report = parse_quarter(Path('data/sec_insider') / (quarter + '_form345.zip'), policy)
        (directory / (quarter + '.json')).write_text(json.dumps(report))
        rows.extend(report['signals'])
    settings = Settings.from_env(Path.cwd())
    study(rows, AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, 'sip'))


if __name__ == '__main__':
    main()
