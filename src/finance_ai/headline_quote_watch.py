"""Catch up delayed headline quote checks without placing orders."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, time
import json
from pathlib import Path
import sqlite3
from time import sleep

from .config import Settings
from .headline_quotes import main as replay_day
from .headline_study import active_policies
from .strategy_experiment import NY, digest
from .tagged_news import archive_path
from .timeutils import utc_now


def schedule(db, policies, directory, now):
    grouped = defaultdict(list)
    for row in db.execute("""SELECT session,policy,article,symbol,cohort,recorded
            FROM headline_calls WHERE session IS NOT NULL AND session!='duplicate'
            ORDER BY session,article"""):
        if row['policy'] in policies:
            item = dict(row)
            grouped[item.pop('session')].append(item)
    status = dict(waiting=[], verified=[], pending=[], conflicts=[])
    for day, rows in grouped.items():
        ready = datetime.combine(datetime.strptime(day,'%Y-%m-%d').date(),time(10,46),NY)
        if now < ready:
            status['waiting'].append(day)
            continue
        path = directory / (day+'.json')
        if not path.exists():
            status['pending'].append(day)
            continue
        try:
            record = json.loads(path.read_bytes())
            data = record['payload']
            valid = (digest(data)==record['sha'] and data['day']==day and data['rows']==rows
                     and set(data['checks'])=={r['symbol'] for r in rows})
        except (OSError, ValueError, TypeError, KeyError):
            valid = False
        status['verified' if valid else 'conflicts'].append(day)
    return status


def cycle():
    settings = Settings.from_env()
    policies = active_policies(json.loads(Path('config/issuer_headline_v2.json').read_bytes()))
    uri = archive_path(settings.database_path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory = sqlite3.Row
        status = schedule(db, policies, Path('research_runs/headline-quotes'), utc_now())
    print(utc_now().isoformat(), status, flush=True)
    completed = 0
    for day in reversed(status['pending']):
        try:
            replay_day(day)
            print(utc_now().isoformat(), 'archived', day, flush=True)
            completed += 1
            if completed >= 2:
                break
        except Exception as error:
            print(utc_now().isoformat(),day,type(error).__name__,flush=True)


if __name__ == '__main__':
    while True:
        try:
            cycle()
        except Exception as error:
            print(utc_now().isoformat(),type(error).__name__,flush=True)
        sleep(900)
