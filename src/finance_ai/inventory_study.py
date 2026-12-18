"""Prospective EIA timing and relative performance, isolated from execution."""
from datetime import datetime, timedelta
import json
import math
from statistics import fmean

from .inventory import URL, summarize
from .inventory_quotes import collect as quote_comparison
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp


def signal(record, week, plan, now):
    data = record['data']
    observed = parse_timestamp(data['observed'])
    if digest(data)!=record['sha'] or data['url']!=URL or not observed or observed>now:
        raise ValueError('Unverified inventory snapshot')
    stats = summarize(data['payload'], observed)
    if stats['week'] != week:
        raise ValueError('Inventory week mismatch')
    released = parse_timestamp(stats['released'])
    if stats['released'][:10]<plan['first_release']:
        return 'prestudy'
    if observed-released>timedelta(minutes=15):
        return 'late'
    if math.isclose(stats['deviation'],0,abs_tol=1e-10):
        return 'tie'
    entry = observed.replace(second=0,microsecond=0)+timedelta(minutes=16)
    return dict(week=week, archive=record['sha'], policy=digest(plan), entry=entry.isoformat(),
                group='above' if stats['deviation']>0 else 'below', deviation=stats['deviation'])


def measure(call, broker, market, now):
    entry = parse_timestamp(call['entry'])
    end = entry+timedelta(hours=1)
    if now < end+timedelta(minutes=16):
        return None
    day = entry.astimezone(NY).date().isoformat()
    calendar = broker.calendar(day,day)
    if len(calendar)!=1 or calendar[0]['date']!=day or market.feed!='sip':
        raise ValueError('Unverified session or market feed')
    def at(key):
        return datetime.fromisoformat(day+'T'+calendar[0][key]).replace(tzinfo=NY)
    if not at('open')<=entry<end<=at('close'):
        return dict(call=call,status='outside_session')
    prices = {}
    last = end-timedelta(minutes=1)
    for symbol in ('DBC','SPY'):
        bars = market.minute_bars(symbol,entry.isoformat(),last.isoformat())
        stamps = [parse_timestamp(b['t']) for b in bars]
        if not stamps or stamps[0]!=entry or stamps[-1]!=last or stamps!=sorted(set(stamps)):
            raise ValueError('Missing or unordered endpoint bars')
        opening, closing = float(bars[0]['o']),float(bars[-1]['c'])
        if not all(math.isfinite(v) and v>0 for v in (opening,closing)):
            raise ValueError('Invalid endpoint price')
        prices[symbol] = dict(open=opening,close=closing,sha=digest(bars))
    dbc,spy = prices['DBC'],prices['SPY']
    excess = dbc['close']*.999/(dbc['open']*1.001)-spy['close']/spy['open']
    return dict(call=call,status='measured',checked=now.isoformat(),prices=prices,excess=excess)


def screen(scores):
    groups = {}
    for name,sign in [('above',-1),('below',1)]:
        values = [s['excess'] for s in scores if s['call']['group']==name]
        groups[name] = dict(n=len(values),mean=fmean(values) if values else None,
                            correct=sum(x*sign>0 for x in values))
    status = 'insufficient_evidence'
    if len(scores)>=30 and min(g['n'] for g in groups.values())>=10:
        passed = (groups['above']['mean']<0<groups['below']['mean']
                  and all(g['correct']>g['n']/2 for g in groups.values()))
        status = 'descriptive_pass' if passed else 'unsupported'
    return dict(status=status,groups=groups,measured=len(scores))


def comparison(scores):
    """Preserve the registered net test and check relative price direction independently."""
    gross = []
    for row in scores:
        prices = row['prices']
        for symbol in ('DBC','SPY'):
            if not all(math.isfinite(prices[symbol][k]) and prices[symbol][k]>0 for k in ('open','close')):
                raise ValueError('Invalid archived inventory prices')
        dbc = prices['DBC']['close']/prices['DBC']['open']
        spy = prices['SPY']['close']/prices['SPY']['open']
        if not math.isclose(row['excess'],dbc*.999/1.001-spy,abs_tol=1e-12):
            raise ValueError('Inventory score disagrees with archived prices')
        gross.append(dict(call=row['call'],excess=dbc-spy))
    original, direction = screen(scores), screen(gross)
    summary = dict(original,net_status=original['status'],direction_status=direction['status'])
    for name, group in summary['groups'].items():
        neutral = direction['groups'][name]
        group.update(gross_mean=neutral['mean'],gross_correct=neutral['correct'],
                     sign_changes=sum((a['excess']>0)-(a['excess']<0) != (b['excess']>0)-(b['excess']<0)
                                      for a,b in zip(scores,gross) if a['call']['group']==name))
    if original['status']=='descriptive_pass' and direction['status']!='descriptive_pass':
        summary['status']='unsupported'
    return summary


def evaluate(root,broker,market,now):
    plan = json.loads((root/'config/eia_dbc_intraday_v1.json').read_bytes())
    folder = root/'research_runs'/'eia-inventory-v1'
    scores, skipped, pending = [], {}, []
    attempted = False
    failures = []
    calls = []
    for path in sorted(folder.glob('????-??-??.json'), reverse=True):
        call = signal(json.loads(path.read_bytes()),path.stem,plan,now)
        if isinstance(call,str):
            skipped[call] = skipped.get(call,0)+1
            continue
        calls.append(call)
        dest = path.with_suffix('.score.json')
        if not dest.exists() and not attempted:
            attempted = True
            try:
                result = measure(call,broker,market,now)
            except Exception as exc:
                failures.append(dict(week=path.stem,error=type(exc).__name__))
                result = None
            if result:
                with dest.open('x') as f:
                    json.dump(dict(result=result,sha=digest(result)),f,allow_nan=False)
        if not dest.exists():
            pending.append(call)
            continue
        saved = json.loads(dest.read_bytes())
        result = saved['result']
        if digest(result)!=saved['sha'] or result['call']!=call:
            raise ValueError('Inventory study evidence mismatch')
        if result['status']=='measured':
            scores.append(result)
        elif result['status']=='outside_session':
            skipped['outside_session'] = skipped.get('outside_session',0)+1
        else:
            raise ValueError('Unknown outcome')
    summary = comparison(scores)
    try:
        summary['quotes'] = quote_comparison(root,calls,broker,market,now)
    except Exception as exc:
        summary['quotes'] = dict(error=type(exc).__name__)
    if failures or any(now >= parse_timestamp(c['entry'])+timedelta(minutes=76) for c in pending):
        summary['status'] = 'pricing_incomplete'
    return dict(summary,skipped=skipped,pending=pending,failures=failures)
