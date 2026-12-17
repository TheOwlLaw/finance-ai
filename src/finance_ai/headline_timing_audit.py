"""Independent read-only check of prospective news assignments and scoring times."""
from contextlib import closing
from datetime import datetime, timedelta
import json
from math import isclose
from pathlib import Path
import sqlite3

from .config import Settings
from .headline_study import active_policies
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY
from .tagged_news import archive_path
from .timeutils import parse_timestamp, utc_now


def audit(rows, calendar, now):
    sessions = []
    for day in calendar:
        def local(key):
            return datetime.fromisoformat(day['date']+'T'+day[key]).replace(tzinfo=NY)
        opening, closing_time = local('open'),local('close')
        if opening>=closing_time or (sessions and opening<=sessions[-1][1]):
            raise ValueError('Invalid calendar order')
        sessions.append((opening,closing_time,day['date']))
    selected, duplicates, results = set(),set(),[]
    for row in rows:
        published,observed,recorded = (parse_timestamp(row[k]) for k in ('created','observed','recorded'))
        if not (published and observed and recorded and published<=observed<=recorded<=now):
            raise ValueError('Invalid news chronology')
        if row['session'] is None:
            raise ValueError('Unassigned news call')
        session = next((s for s in sessions if s[0]>=recorded+timedelta(minutes=15)),None)
        if not session or parse_timestamp(row['closing'])!=session[1]:
            raise ValueError('Incorrect session close')
        opening,close,date = session
        key = row['policy'],row['symbol'],date
        if row['session']=='duplicate':
            if row['excess'] is not None or row['evidence'] is not None:
                raise ValueError('Scored duplicate')
            duplicates.add(key)
            continue
        if row['session']!=date or key in selected:
            raise ValueError('Incorrect or repeated entry')
        selected.add(key)
        if (row['excess'] is None)!=(row['evidence'] is None):
            raise ValueError('Missing score or evidence')
        if row['evidence'] is not None:
            evidence = json.loads(row['evidence'])
            checked = parse_timestamp(evidence['checked'])
            if not checked or not close+timedelta(minutes=16)<=checked<=now:
                raise ValueError('Invalid scoring time')
            stock,spy = (evidence['bars'][s] for s in (row['symbol'],'SPY'))
            expected = stock['c']/stock['o']*999/1001-spy['c']/spy['o']
            if not isclose(expected,row['excess'],rel_tol=0,abs_tol=1e-12):
                raise ValueError('Score differs from recorded bars')
        results.append(dict(symbol=row['symbol'],session=date,scored=row['excess'] is not None,
                            lead_minutes=round((opening-recorded).total_seconds()/60,2)))
    if not duplicates.issubset(selected):
        raise ValueError('Orphan duplicate')
    return results


def main():
    settings = Settings.from_env()
    policies = active_policies(json.loads(Path('config/issuer_headline_v2.json').read_bytes()))
    uri = archive_path(settings.database_path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory = sqlite3.Row
        slots = ','.join('?' for _ in policies)
        rows = db.execute(f"""SELECT h.*,s.created FROM headline_calls h LEFT JOIN stories s
            USING(article,version) WHERE h.policy IN ({slots})""",policies).fetchall()
    if not rows:
        raise ValueError('No active calls')
    stamps = [parse_timestamp(r['recorded']).astimezone(NY).date() for r in rows]
    broker = AlpacaPaperBroker(settings.alpaca_api_key,settings.alpaca_secret_key)
    calendar = broker.calendar(min(stamps).isoformat(),(max(stamps)+timedelta(days=12)).isoformat())
    result = audit(rows,calendar,utc_now())
    print(json.dumps(dict(calls=result,duplicates=len(rows)-len(result))))


if __name__=='__main__':
    main()
