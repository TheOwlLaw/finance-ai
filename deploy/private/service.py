"""Linux systemd entry point. Importing this module never starts a service."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import uuid


WATCHERS = {'chip-policy':'analysis.chip_policy', 'chip-forward':'analysis.chip_forward',
            'downside':'analysis.downside_trial',
            'open-comparison':'open_comparison', 'dal-window':'analysis.dal_window',
            'revision-pair':'analysis.revision_pair', 'commodity-forward':'analysis.commodity_forward',
            'purchase-context':'purchase_context', 'official':'official_watch', 'attention':'official_attention',
            'replay':'noon_checks', 'ownership':'ownership_review',
            'form4':'form4_intake', 'form4-screen':'form4_screen',
            'form4-forward':'form4_forward', 'form4-liquidity':'form4_liquidity',
            'form4-daily':'form4_daily',
            'owner-quotes':'analysis.owner_quotes',
            'glng-pair':'analysis.glng_pair', 'dal-owner':'analysis.dal_owner', 'owner-clusters':'analysis.owner_clusters',
            'ownership-quotes':'ownership_quotes',
            'afternoon':'afternoon_breadth', 'headline-quote':'headline_quote_watch'}


def child_environment(role, env):
    if role in ('worker', 'dashboard'):
        return dict(env)
    allowed = {'HOME', 'LANG', 'LC_ALL', 'PATH', 'TZ', 'PYTHONUNBUFFERED',
               'PYTHONDONTWRITEBYTECODE', 'FINANCE_AI_DB', 'FINANCE_AI_USER_AGENT'}
    if role in {'forecast', 'downside', 'chip-forward', 'open-comparison', 'dal-window', 'revision-pair',
                'commodity-forward', 'attention', 'afternoon', 'headline-quote', 'replay', 'ownership-quotes',
                'form4-screen', 'form4-forward', 'form4-liquidity', 'form4-daily',
                'glng-pair', 'dal-owner', 'owner-clusters', 'owner-quotes'}:
        allowed.update({'ALPACA_API_KEY', 'ALPACA_SECRET_KEY', 'ALPACA_DATA_FEED'})
    child = {key: env[key] for key in allowed if key in env}
    child.update(FINANCE_AI_PAPER_ARMED='false', FINANCE_AI_AUTO_PAPER_ENABLED='false')
    return child


def command(role: str) -> list[str]:
    if role in WATCHERS:
        flags = ['--watch'] if role not in ('official', 'headline-quote', 'purchase-context') else []
        target = WATCHERS[role]
        if not target.startswith('analysis.'):
            target = 'finance_ai.' + target
        return [sys.executable, '-m', target, *flags]
    if role == 'forecast':
        return [sys.executable, '-u', '-m', 'analysis.forecast_watch', '--watch']
    if role == 'worker':
        return [sys.executable, '-m', 'finance_ai.cli', 'serve']
    if role == 'filings':
        return [sys.executable, '-m', 'finance_ai.cli', 'filings-watch']
    if role == 'dashboard':
        return [sys.executable, '-m', 'streamlit', 'run', 'dashboard.py',
                '--server.address', '127.0.0.1', '--server.port', '8501',
                '--server.headless', 'true', '--browser.gatherUsageStats', 'false']
    raise ValueError('Unknown service role')


def main() -> int:
    import fcntl  # Linux only; this package is not a Windows service installer.
    role = sys.argv[1] if len(sys.argv) == 2 else ''
    args = command(role)
    root = Path(__file__).resolve().parents[2]
    if (root / '.env').exists():
        raise RuntimeError('Cloud checkout must not contain a dotenv file')
    logs = root / 'logs'
    logs.mkdir(exist_ok=True)
    with (logs / f'{role}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_id = uuid.uuid4().hex[:12]
        out_path = logs / (f'{role}-watch.log' if role in WATCHERS else f'{role}-{run_id}.log')
        err_path = logs / f'{role}-{run_id}.err.log'
        with out_path.open('a') as stdout, err_path.open('a') as stderr:
            started = datetime.now(timezone.utc).isoformat()
            child = subprocess.Popen(args, cwd=root, stdout=stdout, stderr=stderr,
                                     env=child_environment(role, os.environ))
            def stop(_signum, _frame):
                if child.poll() is None:
                    child.terminate()
            signal.signal(signal.SIGTERM, stop)
            signal.signal(signal.SIGINT, stop)
            name = 'goal-paper' if role == 'worker' else role
            record = {'process_id': child.pid, 'started_at_utc': started,
                      'project': str(root), 'stdout': str(out_path),
                      'stderr': str(err_path), 'python': sys.executable}
            target = logs / f'{name}-session.json'
            temp = target.with_suffix('.tmp')
            temp.write_text(json.dumps(record, indent=2), encoding='utf-8')
            os.replace(temp, target)
            return child.wait()


if __name__ == '__main__':
    raise SystemExit(main())
