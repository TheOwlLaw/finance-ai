"""Compare registered bar outcomes with delayed near-close quote replays."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
import sys

from .afternoon_breadth import load, store
from .config import Settings
from .inventory_quotes import boundary, MissingQuote
from .leadership_forward import stamp
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .tagged_news import archive_path
from .timeutils import parse_timestamp, utc_now


def evaluate(check, symbol, last):
    # The 10:30 exit is irrelevant for a separate near-close horizon.
    failures = [check['failures'][key] for key in ('Entry','Recheck') if key in check['failures']]
    if failures:
        return 'Entry rejected - '+', '.join(dict.fromkeys(failures)), None
    if 'failure' in last:
        return 'Exit rejected - '+last['failure'], None
    first = check['points']['Recheck']
    def gross(s):
        return last['quotes'][s]['bid']/first[s]['ask']
    return 'Passed',100*(gross(symbol)-gross('SPY'))


def table(root,database):
    paths = sorted((root/'research_runs/headline-close').glob('*.json'),reverse=True)[:20]
    if not paths:
        return []
    rows = []
    with closing(sqlite3.connect(archive_path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for path in paths:
            data = load(path)
            source = load(root/'research_runs/headline-quotes'/path.name)
            if data['source']!=digest(source) or source['day']!=path.stem:
                raise ValueError('Opening record changed')
            for r in source['rows']:
                s = r['symbol']
                match = db.execute("""SELECT excess FROM headline_calls WHERE policy=? AND article=?
                    AND symbol=? AND session=? AND recorded=?""",
                    (r['policy'],r['article'],s,path.stem,r['recorded'])).fetchone()
                if not match:
                    raise ValueError('Assignment mismatch')
                state,gap = evaluate(source['checks'][s],s,data['last'][s])
                rows.append({'Session':path.stem,'Symbol':s,'Group':r['cohort'],'Quote checks':state,
                             'Daily bars (pp)':round(100*match[0],3) if match[0] is not None else None,
                             'Quotes (pp)':round(gap,3) if gap is not None else None})
    return rows


def main(day):
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    calendar = AlpacaPaperBroker(*auth).calendar(day,day)
    if len(calendar)!=1 or calendar[0]['date']!=day:
        raise ValueError('Unexpected session')
    opening,end = stamp(calendar[0],'open'),stamp(calendar[0],'close')
    if utc_now()<end+timedelta(minutes=16) or end-opening<=timedelta(minutes=6):
        raise ValueError('Wait for completed session')
    source = load(Path('research_runs/headline-quotes')/(day+'.json'))
    if parse_timestamp(source['opening'])!=opening or source['day']!=day:
        raise ValueError('Opening mismatch')
    path = Path('research_runs/headline-close')/(day+'.json')
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        market = AlpacaMarketData(*auth,feed='sip')
        when = end-timedelta(seconds=5)
        last = {}
        for symbol in source['checks']:
            try:
                last[symbol] = dict(quotes=boundary(market,when,source['limits'],(symbol,'SPY')))
            except MissingQuote as exc:
                last[symbol] = dict(failure=str(exc))
        store(path,dict(source=digest(source),exit=when.isoformat(),last=last))
    for row in table(Path('.'),settings.database_path):
        if row['Session']==day:
            print(row)


if __name__=='__main__':
    main(sys.argv[1])
