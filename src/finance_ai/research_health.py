"""Read bounded local research logs without exposing raw log contents."""
from ast import literal_eval
from datetime import datetime, timezone
import re

from .timeutils import parse_timestamp

WATCHERS = {
    'form4': ('SEC insider filings',5,r'attempted \d+ pending \d+ errors 0'),
    'form4-screen': ('Insider liquidity screen',15,r'checked'),
    'form4-daily': ('Insider forecast scoring',5,r'checked'),
    'official': ('Public trading news',15,r'\d+ \d+'),
    'attention': ('Attention predictions',5,r'\d+ stories \d+ calls'),
    'afternoon': ('Afternoon breadth',5,r'checked'),
    'headline-quote': ('Headline liquidity',15,None),
}


def inspect(key, lines, now):
    name,interval,pattern = WATCHERS[key]
    result = {'Collector':name,'Interval (min)':interval,'Last check (UTC)':None,'Status':'No record'}
    for line in reversed(lines):
        stamp,_,message = line.strip().partition(' ')
        if not re.match(r'^\d{4}-\d\d-\d\dT',stamp):
            continue
        observed = parse_timestamp(stamp)
        if observed is None:
            continue
        if key=='headline-quote' and message.startswith('archived '):
            continue
        result['Last check (UTC)'] = observed.strftime('%Y-%m-%d %H:%M:%S')
        age = (now-observed).total_seconds()
        status = 'Check failed'
        if pattern and re.fullmatch(pattern,message):
            status = 'Recent'
        if key=='form4' and re.fullmatch(r'attempted 0 pending [1-9][0-9]* errors [1-9][0-9]*',message):
            status = 'Pending retry'
        if key=='headline-quote' and message.startswith('{'):
            try:
                state = literal_eval(message)
                if isinstance(state,dict) and all(isinstance(state.get(k),list)
                        for k in ('waiting','verified','pending','conflicts')):
                    status = 'Archive conflict' if state['conflicts'] else 'Recent'
            except (SyntaxError,ValueError,RecursionError):
                pass
        result['Status'] = 'Clock mismatch' if age<0 else 'Overdue' if age>interval*60+120 else status
        break
    return result


def checks(root,now):
    rows = []
    for key in WATCHERS:
        path = root/'logs'/(key+'-watch.log')
        try:
            with path.open('rb') as stream:
                stream.seek(max(0,stream.seek(0,2)-16384))
                lines = stream.read().decode('utf8',errors='replace').splitlines()
                if key == 'form4-daily' and lines and lines[-1].startswith('['):
                    # Older scoring workers print a single-row history without a timestamp.
                    written = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
                    try:
                        history = literal_eval(lines[-1])
                        if history == [] or (isinstance(history, list) and len(history) == 1
                                             and isinstance(history[0], dict) and 'Session' in history[0]):
                            lines.append(written.isoformat()+' checked')
                    except (ValueError, SyntaxError, RecursionError):
                        lines.append(written.isoformat()+' invalid')
        except OSError:
            lines = []
        rows.append(inspect(key,lines,now))
    return rows
