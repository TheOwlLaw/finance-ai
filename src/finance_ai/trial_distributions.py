"""Read-only supplemental distribution estimate. Never credits paper buying power."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import json
import math
from tempfile import NamedTemporaryFile
from .strategy_experiment import digest
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .storage import Database
from .timeutils import parse_timestamp, utc_now
from .trial_ledger import read_trial_snapshot


def estimate(snapshot, market):
    return calculate(snapshot, lambda *args: market.corporate_actions(*args))


def calculate(snapshot, corporate_actions):
    report = snapshot['report']
    if report.get('comparison_status') != 'measured':
        return {'status': report.get('comparison_status', 'not_measured')}
    end = date.fromisoformat(snapshot['marks'][-1]['execution_session'])
    holdings = []
    for row in snapshot['orders']:
        try:
            qty = Decimal(str(row['filled_qty']))
        except InvalidOperation:
            return {'status': 'review_holdings'}
        if not qty.is_finite() or qty < 0:
            return {'status': 'review_holdings'}
        if not qty:
            continue
        if row.get('side') not in ('buy', 'sell') or row.get('leg') not in ('strategy', 'control'):
            return {'status': 'review_holdings'}
        day = date.fromisoformat(row['execution_session'])
        stamp = parse_timestamp(row['filled_at'])
        if not stamp or stamp.astimezone(ZoneInfo('America/New_York')).date() != day or day > end:
            return {'status': 'review_fill_dates'}
        holdings.append((day, row['symbol'], row['leg'], qty if row['side']=='buy' else -qty))
    if not holdings:
        return {'status': 'review_holdings'}
    # Validate overnight balances even on sessions with no recorded dividend.
    # A later purchase must not mask a previous oversale.
    balances = {}
    for day, symbol, leg, delta in sorted(holdings, key=lambda h: (h[0], -h[3])):
        key = (symbol, leg)
        balances[key] = balances.get(key, Decimal(0)) + delta
        if balances[key] < 0:
            return {'status': 'review_holdings'}
    start = min(h[0] for h in holdings)
    symbols = {h[1] for h in holdings}
    totals = dict(strategy=Decimal(0), control=Decimal(0))
    evidence, seen, ex_dates = [], set(), set()
    # Include late processing while excluding future ex-dates from the valuation.
    actions = corporate_actions(symbols, (start-timedelta(days=90)).isoformat(),
                                       (end+timedelta(days=90)).isoformat())
    for kind, action in actions:
        if action['symbol'] not in symbols or not action.get('id') or action['id'] in seen:
            return {'status': 'review_action_identity'}
        seen.add(action['id'])
        if kind != 'cash_dividends':
            return {'status': 'review_corporate_action', 'kind': kind}
        ex = date.fromisoformat(action['ex_date'])
        if not start < ex <= end:
            continue
        # Provider corrections can carry distinct IDs. Do not guess whether
        # two ordinary payments on the same ex-date are cumulative.
        identity = (action['symbol'], ex)
        if identity in ex_dates:
            return {'status': 'review_action_identity'}
        ex_dates.add(identity)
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


def return_comparison(snapshot, supplemental):
    """Compare accrued cash on the same initial capital as the price ledger."""
    report = snapshot["report"]
    if report.get("comparison_status") != "measured" or supplemental.get("status") != "provisional":
        return None
    budget = float(snapshot["plan"]["initial_cash_each_leg"])
    if not math.isfinite(budget) or budget <= 0:
        return None
    rows = []
    for key, label in (("strategy", "Momentum"), ("control", "SPY")):
        price = report["returns_after_modeled_costs"][key]
        cash = supplemental[key]
        adjusted = price + cash / budget
        if not all(math.isfinite(x) for x in (price, cash, adjusted)) or cash < 0:
            return None
        rows.append(dict(label=label, price=price, cash=cash, adjusted=adjusted))
    price_gap = rows[0]["price"] - rows[1]["price"]
    gap = rows[0]["adjusted"] - rows[1]["adjusted"]
    if not (math.isclose(price_gap, report["excess_return"], abs_tol=1e-12)
            and math.isclose(gap, supplemental["spread"], abs_tol=1e-12)):
        return None
    return dict(rows=rows, gap=gap, reversal=min(price_gap, gap) < -1e-12 and max(price_gap, gap) > 1e-12)


def cache_path(database_path):
    return Path(str(database_path) + '.distributions.json')


def basis(snapshot):
    report = snapshot['report']
    fills = [[o[k] for k in ('symbol','leg','side','execution_session','filled_at','filled_qty')]
             for o in snapshot['orders'] if o['filled_qty']]
    return digest([report['trial_id'], report['plan_hash'], report['armed_at'],
                   snapshot['marks'][-1]['execution_session'], fills])


def cached_estimate(database_path, snapshot):
    """Reuse accruals only for matching fills and session. Always revalue the spread."""
    if snapshot['report'].get('comparison_status') != 'measured':
        return None
    try:
        data = json.loads(cache_path(database_path).read_text(encoding='utf8'))
        if data['basis'] != basis(snapshot):
            return None
        age = (utc_now() - parse_timestamp(data['checked'])).total_seconds()
        if not 0 <= age < 3600:
            return None
        if data['status'] != 'provisional':
            return {'status':'review_required'}
        if data['checksum'] != digest([data['basis'],data['checked'],data['actions']]):
            return None
        # Recompute entitlement from the matched ledger, including ex-day sales.
        replay = calculate(snapshot, lambda *_: data['actions'])
        if replay['status'] != 'provisional':
            return {'status':'review_required'}
        amounts = replay['gross_accruals']
        strategy, control = (float(amounts[key]) for key in ('strategy','control'))
        if not all(math.isfinite(v) and v >= 0 for v in (strategy, control)):
            return None
        return dict(status='provisional', checked=data['checked'], strategy=strategy, control=control,
                    spread=replay['estimated_excess'], evidence=replay['evidence'])
    except (OSError, KeyError, ValueError, TypeError, AttributeError, OverflowError, InvalidOperation):
        return None


def refresh(trial):
    snapshot = read_trial_snapshot(trial.database, trial.trial_id, trial.plan_hash)
    status = snapshot['report'].get('comparison_status')
    if status != 'measured':
        return status or 'not_measured'
    cached = cached_estimate(trial.database.path, snapshot)
    if cached:
        return cached['status']
    actions = []

    def capture(*args):
        actions.extend(trial.history.corporate_actions(*args))
        return actions

    result = calculate(snapshot, capture)
    path = cache_path(trial.database.path)
    payload = dict(basis=basis(snapshot), checked=utc_now().isoformat(), status=result['status'],
                   actions=actions)
    payload['checksum'] = digest([payload['basis'],payload['checked'],actions])
    with NamedTemporaryFile(mode='w', dir=path.parent, delete=False, encoding='utf8') as temp:
        json.dump(payload, temp, allow_nan=False)
    Path(temp.name).replace(path)
    return result['status']


def main():
    settings = Settings.from_env()
    plan = json.loads(Path('config/paper_trial_v1.json').read_text(encoding='utf8'))
    snapshot = read_trial_snapshot(Database(settings.database_path), plan['trial_id'])
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key)
    print(json.dumps(estimate(snapshot, market), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
