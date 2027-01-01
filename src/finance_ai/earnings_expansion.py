"""Extend the earnings reaction screen to a declared, separate issuer cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .config import Settings
from .earnings_reaction import evaluate_events
from .filing_research import normalize_cik, parse_submissions
from .guidance_experiment import cache_calendar, cache_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .sec_filing_history import HistoricalFilingFetch
from .strategy_experiment import digest
from .timeutils import utc_now


def run(parent, declaration, directory, user_agent, market, calendar_provider):
    issuers = declaration['issuers']
    symbols = {issuer['symbol'] for issuer in issuers}
    if (digest(parent) != declaration['parent_plan_hash'] or not issuers
            or symbols.intersection(parent['symbols']) or len(symbols) != len(issuers)
            or len({normalize_cik(issuer['cik']) for issuer in issuers}) != len(issuers)):
        raise ValueError('The expansion must use the original rule and a separate issuer cohort')
    plan = {**parent, 'symbols': sorted(symbols), 'issuers': issuers,
            'market_data_start': declaration['market_data_start'],
            'market_data_end_exclusive': declaration['market_data_end_exclusive']}
    directory.mkdir(parents=True, exist_ok=True)
    declaration_path = directory / 'declaration.json'
    manifest = {'parent': parent, 'expansion': declaration}
    if declaration_path.exists():
        if json.loads(declaration_path.read_text(encoding='utf-8'))['manifest'] != manifest:
            raise ValueError('Research directory contains a different declaration')
    else:
        with declaration_path.open('x', encoding='utf-8') as stream:
            json.dump({'declared_at': utc_now().isoformat(), 'manifest': manifest}, stream, indent=2)

    fetch = HistoricalFilingFetch(directory / 'sec_responses', plan['filing_dates'],
                                 declaration['max_history_files_per_issuer'])
    documents, coverage = [], {}
    for issuer in issuers:
        symbol = issuer['symbol']
        try:
            address = f"https://data.sec.gov/submissions/CIK{normalize_cik(issuer['cik'])}.json"
            raw = fetch(address, user_agent, accept='application/json')
            assembled = json.loads(raw)
            assembled.pop('_research_assembly_time', None)
            raw = json.dumps(assembled, sort_keys=True).encode()
            metadata_hash = hashlib.sha256(raw).hexdigest()
            evidence = directory / f'{symbol}-{metadata_hash}.json'
            if evidence.exists() and evidence.read_bytes() != raw:
                raise ValueError('Saved metadata differs from expected evidence')
            if not evidence.exists():
                evidence.write_bytes(raw)
            rows = parse_submissions(raw, issuer, utc_now(), 1, plan['filing_dates'])
            originals = [row for row in rows if row['form'] == '8-K']
            earnings = [row for row in originals if '2.02' in row['items']]
            unknown = sum(not row['items'] for row in originals)
            coverage[symbol] = {'original_8k': len(originals), 'earnings_8k': len(earnings),
                                'unknown_items': unknown, 'metadata_hash': metadata_hash,
                                'status': 'ok' if earnings and not unknown else 'incomplete'}
            documents.extend({**row, 'metadata_hash': metadata_hash} for row in earnings)
        except Exception as exc:
            coverage[symbol] = {'status': 'error', 'error_type': type(exc).__name__}
        print(json.dumps({'issuer': symbol, **coverage[symbol]}), flush=True)
    sessions = cache_calendar(directory, plan, calendar_provider)
    prices, failures = cache_prices(directory / 'prices', plan, market,
                                   lambda row: print(json.dumps(row), flush=True))
    if set(prices[plan['benchmark']]) != set(sessions):
        raise ValueError('SPY archive does not cover the independent trading calendar')
    result = evaluate_events(documents, prices, sessions, plan)
    if failures or any(item['status'] != 'ok' for item in coverage.values()):
        result['decision'] = 'rejected'
        result['rejection_reasons'].append('Declared issuer coverage is incomplete')
    result.update(expansion_hash=digest(declaration), filing_coverage=coverage, price_failures=failures,
                  calendar_hash=digest(sessions),
                  price_hashes={symbol: digest(values) for symbol, values in prices.items()})
    result_path = directory / f"result-{digest(result)[:16]}.json"
    if result_path.exists():
        if json.loads(result_path.read_text(encoding='utf-8')) != result:
            raise ValueError('Saved result does not match its digest')
    else:
        with result_path.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    settings = Settings.from_env(root)
    if not settings.alpaca_api_key or not settings.alpaca_secret_key:
        parser.error('Alpaca data and calendar credentials are required')
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, 'sip')
    calendar = AlpacaPaperBroker(settings.alpaca_api_key, settings.alpaca_secret_key).calendar
    parent = json.loads((root / 'config/earnings_reaction_v1.json').read_text(encoding='utf-8'))
    declaration = json.loads((root / 'config/earnings_reaction_expansion_v1.json').read_text(encoding='utf-8'))
    result = run(parent, declaration, args.output_dir, settings.user_agent, market, calendar)
    print(json.dumps({'decision': result['decision'], 'counts': result['counts'],
                      'rejection_reasons': result['rejection_reasons'],
                      'annual': {cost: scenario['annual'] for cost, scenario in result['scenarios'].items()}}))


if __name__ == '__main__':
    main()
