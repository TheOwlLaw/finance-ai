"""Verified noon snapshots for locally archived premarket picks."""
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

from .config import Settings
from .cross_market import forecast
from .opening_comparison import compare, PendingReplay
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .timeutils import utc_now


def verify(record, plan, strategy):
    p = record['payload']
    if (digest(p)!=record['sha'] or p['plan']!=plan or p['strategy']!=strategy
            or p['days']!=sorted(set(p['days']))
            or forecast(plan,strategy,p['days'],p['bars'])!=p['result']):
        raise ValueError('Cannot reproduce premarket picks')


def display(snapshot):
    if digest(snapshot['payload'])!=snapshot['sha']:
        raise ValueError('Invalid snapshot')
    result = snapshot['payload']['result']
    row = {'Session':result['entry'][:10]}
    for key in ('original','target','benchmark'):
        symbol = result[key]
        value = result['last'][symbol]['bid']/result['first'][symbol]['ask']-1
        if value!=result['returns'][symbol]:
            raise ValueError('Return differs from quotes')
        row[key] = f'{symbol} {100*value:+.3f}%'
    return row


def directory_for(closing):
    return Path('research_runs') / ('closing-checks' if closing else 'noon-checks')


def table(root, *, closing=False):
    directory = root/directory_for(closing)
    return [display(json.loads(p.read_bytes())) for p in sorted(directory.glob('*.json'), reverse=True)[:20]]


def main(*, closing=False, watching=False):
    plan = json.loads(Path('config/cross_market_shadow_v1.json').read_bytes())
    trial = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    market = AlpacaMarketData(*auth,feed='sip')
    dest = directory_for(closing)
    dest.mkdir(parents=True,exist_ok=True)
    for path in sorted((Path('research_runs')/plan['id']).glob('????-??-??.json')):
        try:
            out = dest/path.name
            if watching and out.exists():
                continue
            record = json.loads(path.read_bytes())
            verify(record,plan,trial['strategy'])
            if out.exists():
                saved = json.loads(out.read_bytes())
                if saved['payload']['result']['forecast']!=record['sha']:
                    raise ValueError('Forecast changed')
            else:
                try:
                    result = compare(record,trial,broker,market,utc_now(),closing=closing)
                except PendingReplay:
                    print(path.stem, 'pending')
                    continue
                payload = dict(result=result,checked=utc_now().isoformat(),trial=digest(trial))
                saved = dict(payload=payload,sha=digest(payload))
                temp = out.with_suffix('.'+uuid4().hex+'.tmp')
                temp.write_text(json.dumps(saved,allow_nan=False))
                temp.rename(out)
            print(display(saved))
        except Exception as exc:
            if not watching:
                raise
            print(path.stem, type(exc).__name__, flush=True)


def watch():
    while True:
        for closing in (False, True):
            try:
                main(closing=closing, watching=True)
            except Exception as exc:
                print('cycle', type(exc).__name__, flush=True)
        print(utc_now().isoformat(), 'checked', flush=True)
        time.sleep(900)


if __name__=='__main__':
    if '--watch' in sys.argv:
        watch()
    else:
        main(closing='--close' in sys.argv)
