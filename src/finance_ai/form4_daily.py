"""Freeze the first complete next-session screen and replay delayed SIP quotes."""
from datetime import timedelta
from pathlib import Path
from time import sleep
import sys
from uuid import uuid4

from .afternoon_breadth import load, store
from .form4_forward import clients
from .form4_liquidity import sample, simulate
from .form4_screen import ROOT as SCREEN, BUFFER
from .leadership_forward import stamp
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/form4-daily-v1')


def missing_sessions(root, frozen, now):
    """Audit the overlapping registered calendars without assuming weekday openings."""
    from . import weekly_report, downside_report
    calendar = {}
    for source, pin in (("analysis/revision_pair_registration.json", weekly_report.PIN),
                        (downside_report.SOURCE, downside_report.PIN)):
        record = load(root/source)
        if digest(record) != pin:
            raise ValueError("Unverified session calendar")
        for day in record["calendar"]:
            cutoff = stamp(day, "open") - BUFFER
            if calendar.setdefault(day["date"], cutoff) != cutoff:
                raise ValueError("Conflicting session calendars")
    recorded = {row["Session"] for row in frozen}
    return sorted(day for day, cutoff in calendar.items() if now >= cutoff and day not in recorded)


def register(screen, day, captured):
    checked = parse_timestamp(screen['checked'])
    rows = screen['rows']
    if (screen['session'] != day['date'] or
            not checked <= captured < stamp(day, 'open') - BUFFER or
            [r['Symbol'] for r in rows] != sorted(screen['picks']) or
            'SPY' in screen['picks'] or
            any(not times or any(parse_timestamp(t) > checked for t in times.values())
                for times in screen['picks'].values()) or
            any(r['Passes'] is None or r['Result'].startswith('Unavailable')
                or (r['Result'] == 'Review' and r['Passes'] < 3) for r in rows)):
        raise ValueError('Late or incomplete screen')
    return dict(day=day, captured=captured.isoformat(), screen=screen,
                targets=[r['Symbol'] for r in rows if r['Result'] == 'Review'])


def score(call, quotes):
    if quotes['registration'] != digest(call):
        raise ValueError('Unrelated quote archive')
    assets = {s: dict(tradable=True, fractionable=True) for s in call['targets']}
    result = simulate(assets, quotes['entry'], quotes['exit'],
                      allocation=100 / max(1, len(assets)))
    if result['status'] == 'All cash':
        result['status'] = 'Entries failed' if assets else 'No qualifiers'
    return result


LAST = Path('research_runs/form4-last-v1')


def save_last(folder, call, clock=utc_now):
    """Keep a separate last complete screen, never revise the first call."""
    day = call['day']
    captured = parse_timestamp(call['captured'])
    if call != register(call['screen'], day, captured):
        raise ValueError('Invalid last screen')
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (day['date'] + '.json')
    if path.exists():
        old = load(path)
        if old['day'] != day:
            raise ValueError('Changed calendar')
        if parse_timestamp(old['screen']['checked']) >= parse_timestamp(call['screen']['checked']):
            return False
    if path.with_suffix('.quotes.json').exists():
        raise ValueError('Already scored')
    temp = folder / (uuid4().hex + '.tmp')
    try:
        store(temp, call)
        if not captured <= clock() < stamp(day, 'open') - BUFFER:
            return False
        temp.replace(path)
        return True
    finally:
        temp.unlink(missing_ok=True)


def history(root=Path('.'), market=None, *, last=False):
    rows = []
    folder = LAST if last else ROOT
    for path in sorted((root/folder).glob('????-??-??.json'), reverse=True):
        call = load(path)
        day = call['day']
        if (path.stem != day['date'] or
                call != register(call['screen'], day, parse_timestamp(call['captured']))):
            raise ValueError('Invalid frozen call')
        out = path.with_suffix('.quotes.json')
        close = stamp(day, 'close')
        ready = utc_now() >= close + timedelta(minutes=16)
        if market is not None and ready and not out.exists():
            symbols = ['SPY', *call['targets']]
            store(out, dict(registration=digest(call),
                            entry=sample(market, stamp(day, 'open') + timedelta(minutes=5), symbols),
                            exit=sample(market, close - timedelta(seconds=5), symbols)))
        result = score(call, load(out)) if out.exists() else {}
        if last and utc_now() < stamp(day, 'open') - BUFFER:
            result = dict(status='Provisional')
        rows.append({'Session': path.stem, 'Captured UTC': call['captured'],
                     'Companies': len(call['screen']['picks']),
                     'Picks': ', '.join(call['targets']) or 'Cash',
                     'Status': result.get('status', 'Awaiting quotes' if ready else 'Pending'),
                     'Strategy %': result['value']-100 if 'value' in result else None,
                     'SPY %': result['benchmark']-100 if 'benchmark' in result else None,
                     'Gap (pp)': result.get('gap')})
    return rows


def cycle():
    broker, market = clients()
    try:
        clock = broker.clock()
        opening = parse_timestamp(clock['next_open'])
        date = opening.date().isoformat()
        path = ROOT/(date+'.json')
        latest = SCREEN/'latest.json'
        if (not clock['is_open'] and utc_now() < opening-BUFFER and
                latest.exists()):
            day, = broker.calendar(date, date)
            screen = load(latest)
            now = utc_now()
            if stamp(day, 'open') != opening or abs((now-parse_timestamp(clock['timestamp'])).total_seconds()) > 30:
                raise ValueError('Clock mismatch')
            if screen['session'] == date:
                ROOT.mkdir(parents=True, exist_ok=True)
                call = register(screen, day, now)
                if not path.exists():
                    store(path, call)
                save_last(LAST, call)
    finally:
        print(history(market=market)[:1], flush=True)
        print("Last screen", history(market=market, last=True)[:1], flush=True)


if __name__ == '__main__':
    while True:
        try:
            cycle()
            print(utc_now().isoformat(), 'checked', flush=True)
        except Exception as exc:
            if '--watch' not in sys.argv:
                raise
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
        if '--watch' not in sys.argv:
            break
        sleep(300)
