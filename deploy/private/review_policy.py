"""Export an unarmed, credential-free host template or fingerprint effective policy."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from finance_ai.config import Settings

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ('poll_seconds', 'gdelt_enabled', 'paper_max_order_notional',
          'paper_max_position_notional', 'paper_max_daily_loss', 'auto_categories',
          'auto_min_confidence', 'auto_order_notional', 'auto_max_daily_orders',
          'auto_max_daily_notional', 'auto_max_concurrent_positions',
          'auto_cooldown_seconds', 'auto_max_hold_seconds')


def policy(settings):
    if settings.alpaca_data_feed not in ('iex', 'sip'):
        raise ValueError('Unexpected quote feed')
    values = {'ALPACA_DATA_FEED':settings.alpaca_data_feed}
    for field in FIELDS:
        value = getattr(settings, field)
        if field == 'auto_categories':
            if not all(re.fullmatch('[a-zA-Z0-9_-]+', item) for item in value):
                raise ValueError('Invalid category in paper policy')
            value = ','.join(value)
        elif not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('Invalid numeric policy')
        else:
            value = str(value).lower()
        values['FINANCE_AI_'+field.upper()] = value
    return values


def fingerprint(settings):
    plan = json.loads((ROOT/'config/paper_trial_v1.json').read_bytes())
    payload = json.dumps([policy(settings), plan], sort_keys=True, allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def export(settings, destination):
    values = policy(settings)
    # Do not read the local dotenv as text or copy arbitrary environment keys.
    lines = ['ALPACA_API_KEY=', 'ALPACA_SECRET_KEY=',
             'FINANCE_AI_DB=/srv/finance-ai/data/rapid_events.sqlite3',
             'FINANCE_AI_USER_AGENT="FinanceAIResearch/0.1 replace-with-contact"',
             'FINANCE_AI_PAPER_ARMED=false', 'FINANCE_AI_AUTO_PAPER_ENABLED=false',
             'PYTHONUNBUFFERED=1', 'PYTHONDONTWRITEBYTECODE=1', 'HOME=/srv/finance-ai/data']
    with destination.open('x', encoding='ascii', newline='\n') as stream:
        stream.write('\n'.join(lines + [f'{k}={v}' for k,v in values.items()])+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path)
    parser.add_argument('--expect')
    args = parser.parse_args()
    settings = Settings.from_env(ROOT)
    actual = fingerprint(settings)
    if args.expect and args.expect != actual:
        parser.error('Effective policy differs from reviewed policy')
    if args.export:
        export(settings, args.export)
    print(json.dumps(dict(policy_sha256=actual, fields=len(policy(settings)),
                          effective_armed=settings.paper_trading_armed,
                          effective_auto=settings.auto_paper_enabled)))
