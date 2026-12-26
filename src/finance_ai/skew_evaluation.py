"""Read-only prospective skew evaluation against already scored SPY returns."""
import json
import math
from pathlib import Path

from .strategy_experiment import digest, NY
from .timeutils import parse_timestamp


def auc(rows, field):
    losses = [r[field] for r in rows if r['net'] < 0]
    others = [r[field] for r in rows if r['net'] >= 0]
    if not losses or not others:
        return None
    return sum((a>b)+0.5*(a==b) for a in losses for b in others)/(len(losses)*len(others))


def metrics(rows):
    return dict(count=len(rows), losses=sum(r['net']<0 for r in rows),
                skew_auc=auc(rows,'skew'), realized_auc=auc(rows,'realized'))


def summarize(rows):
    selected, mature = [], []
    last = None
    reserved = False
    for row in sorted(rows,key=lambda r:r['first']):
        if row['net'] is not None:
            mature.append(row)
        if reserved or (last is not None and row['first'] <= last):
            continue
        if row['net'] is None:
            reserved = True
            continue
        selected.append(row)
        last = row['last']
    primary = metrics(selected)
    enough = primary['count']>=20 and min(primary['losses'],primary['count']-primary['losses'])>=5
    status = 'insufficient_evidence'
    if enough:
        status = 'descriptive_pass' if primary['skew_auc']>max(.5,primary['realized_auc']) else 'rejected'
    return dict(status=status,nonoverlapping=primary,all_mature=metrics(mature),
                pending=len(rows)-len(mature),reserved=reserved)


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def paired(path, options):
    saved, archive = read(path), read(options)
    p, data = saved['payload'],archive['data']
    opening = parse_timestamp(p['next_open'])
    observed = parse_timestamp(data['observed'])
    if (digest(p)!=saved['sha'] or digest(data)!=archive['sha'] or data['forecast']!=saved['sha']
            or data['feed']!='indicative' or p['result']['day']!=path.stem
            or not parse_timestamp(p['observed'])<=observed<opening):
        raise ValueError('Inconsistent or late snapshot')
    spy = data['results']['SPY']
    if spy['status']!='measured':
        return None
    row = dict(first=opening.astimezone(NY).date().isoformat(),skew=spy['skew_points'],
               realized=p['result']['stats']['SPY']['annual_vol'],net=None)
    if not all(math.isfinite(row[key]) for key in ('skew', 'realized')):
        raise ValueError('Invalid risk score')
    outcome = path.with_suffix('.score.json')
    if outcome.exists():
        record = read(outcome)
        result = record['result']
        if (record['sha']!=saved['sha'] or result['status']!='measured' or result['first']!=row['first']
                or result['last']<=row['first'] or result['last']>parse_timestamp(record['checked']).astimezone(NY).date().isoformat()):
            raise ValueError('Unmatched outcome')
        row.update(last=result['last'],net=result['returns']['benchmark'])
        if not math.isfinite(row['net']):
            raise ValueError('Invalid benchmark outcome')
    return row


def evaluate(root):
    plan = read(root/'config/spy_skew_risk_v1.json')
    directory = root/'research_runs'
    rows, missing, invalid = [], 0, []
    for path in sorted((directory/'cross-market-shadow-v1').glob('????-??-??.json')):
        if path.stem<plan['first_signal']:
            continue
        options = directory/'indicative-skew-v1'/path.name
        if not options.exists():
            missing += 1
            continue
        try:
            row = paired(path,options)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            invalid.append(path.stem)
            continue
        if row is None:
            missing += 1
        else:
            rows.append(row)
    report = summarize(rows)
    if invalid:
        report['status']='review_required'
    return dict(report,missing=missing,invalid=invalid,plan_hash=digest(plan))


if __name__=='__main__':
    print(json.dumps(evaluate(Path.cwd()),indent=2,allow_nan=False))
