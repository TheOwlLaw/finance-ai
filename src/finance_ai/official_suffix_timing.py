"""Retrospective timing check for delayed issuer headlines, outside the forward study."""
from datetime import timedelta
from pathlib import Path

from .afternoon_breadth import load, store
from .config import Settings
from .form4_forward import clients
from .inventory_quotes import boundary, MissingQuote
from .leadership_forward import stamp
from .official_statements import reports, suffix_purchase
from .strategy_experiment import digest, NY
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/official-suffix-timing')
LIMITS = dict(max_age_seconds=15,max_spread_bps=15,max_skew_seconds=5)


def times(row, day):
    opened = stamp(day,'open')
    published = parse_timestamp(row['published'])
    observed = parse_timestamp(row['observed'])
    end = stamp(day,'close')-timedelta(minutes=5)
    if not published or not observed or not published < opened < observed or observed.date()!=opened.date():
        return None
    start = opened+timedelta(minutes=5)
    delayed = observed+timedelta(minutes=1)
    if not start < delayed < end:
        return None
    return [start,delayed,end]


def gaps(symbol, points):
    def excess(i):
        def net(s):
            return points[-1][s]['bid']*.999/(points[i][s]['ask']*1.001)-1
        return round((net(symbol)-net('SPY'))*100,3)
    return dict(opening_pp=excess(0), delayed_pp=excess(1))


def main():
    broker, market = clients()
    ROOT.mkdir(exist_ok=True,parents=True)
    for row in reports(Settings.from_env().database_path,suffix_purchase):
        symbol = row['symbol']
        date = parse_timestamp(row['observed']).astimezone(NY).date().isoformat()
        days = broker.calendar(date,date)
        if not days or utc_now()<stamp(days[0],'close')+timedelta(minutes=16):
            continue
        grid = times(row,days[0])
        if not grid:
            continue
        key = digest([row, LIMITS, [t.isoformat() for t in grid]])
        path = ROOT/(key+'.json')
        if not path.exists():
            try:
                points = [boundary(market,t,LIMITS,(symbol,'SPY')) for t in grid]
            except MissingQuote as exc:
                print(symbol,'unmeasured',exc)
                continue
            store(path,dict(key=key,points=points))
        record = load(path)
        if record['key']!=key:
            raise ValueError('Different quote study')
        print(date,symbol,gaps(symbol,record['points']),flush=True)


if __name__=='__main__':
    main()
