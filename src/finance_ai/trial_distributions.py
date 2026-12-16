"""Read-only supplemental distribution estimate. Never credits paper buying power."""
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .storage import Database
from .timeutils import parse_timestamp, utc_now
from .trial_ledger import read_trial_snapshot


def estimate(snapshot, market):
    report = snapshot['report']
    if report.get('comparison_status') != 'measured':
        return {'status': report.get('comparison_status', 'not_measured')}
    end = date.fromisoformat(snapshot['marks'][-1]['execution_session'])
    holdings = []
    for row in snapshot['orders']:
        qty = Decimal(str(row['filled_qty']))
        if not qty:
            continue
        day = date.fromisoformat(row['execution_session'])
        stamp = parse_timestamp(row['filled_at'])
        if not stamp or stamp.astimezone(ZoneInfo('America/New_York')).date() != day or day > end:
            return {'status': 'review_fill_dates'}
        holdings.append((day, row['symbol'], row['leg'], qty if row['side']=='buy' else -qty))
    start = min(h[0] for h in holdings)
    symbols = {h[1] for h in holdings}
    totals = dict(strategy=Decimal(0), control=Decimal(0))
    evidence, seen = [], set()
    # Include late processing while excluding future ex-dates from the valuation.
    actions = market.corporate_actions(symbols, (start-timedelta(days=90)).isoformat(),
                                       (end+timedelta(days=90)).isoformat())
    for kind, action in actions:
        if action['symbol'] not in symbols or action['id'] in seen:
            return {'status': 'review_action_identity'}
        seen.add(action['id'])
        if kind != 'cash_dividends':
            return {'status': 'review_corporate_action', 'kind': kind}
        ex = date.fromisoformat(action['ex_date'])
        if not start < ex <= end:
            continue
        rate = Decimal(str(action['rate']))
        if action.get('special') is not False or not rate.is_finite() or rate <= 0:
            return {'status': 'review_distribution'}
        for leg in totals:
            qty = sum((q for day, symbol, book, q in holdings
                       if day < ex and book == leg and symbol == action['symbol']), Decimal(0))
            if qty < 0:
                return {'status': 'review_holdings'}
            if qty:
                totals[leg] += qty * rate
                evidence.append(dict(leg=leg, shares=str(qty), amount=str(qty*rate), action=action))
    budget = Decimal(str(snapshot['plan']['initial_cash_each_leg']))
    difference = float((totals['strategy'] - totals['control']) / budget)
    return dict(status='provisional', observed_at=utc_now().isoformat(), through=end.isoformat(),
                gross_accruals={k:str(v) for k,v in totals.items()}, evidence=evidence,
                price_excess=report['excess_return'], estimated_excess=report['excess_return']+difference,
                economic_total_return_verified=False)


def main():
    settings = Settings.from_env()
    plan = json.loads(Path('config/paper_trial_v1.json').read_text(encoding='utf8'))
    snapshot = read_trial_snapshot(Database(settings.database_path), plan['trial_id'])
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key)
    print(json.dumps(estimate(snapshot, market), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
