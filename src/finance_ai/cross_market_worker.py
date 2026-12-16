"""Bounded research work following a closed-market paper cycle."""
from datetime import timedelta
import json

from .cross_market import capture
from .option_context import capture_options
from .cross_market_score import score
from .strategy_experiment import NY
from .timeutils import parse_timestamp, utc_now


def score_oldest(directory, plan, strategy, broker, market, now):
    for path in sorted(directory.glob('????-??-??.json')):
        output = path.with_suffix('.score.json')
        if output.exists():
            continue
        saved = json.loads(path.read_text(encoding='utf8'))
        payload = saved['payload']
        if (payload['plan'] != plan or payload['strategy'] != strategy
                or payload['result']['day'] != path.stem):
            raise ValueError('Unrecognized forecast')
        start = parse_timestamp(payload['next_open']).astimezone(NY).date()
        calendar = broker.calendar(start.isoformat(),(start+timedelta(days=50)).isoformat())
        result = score(saved,calendar,now,market)
        if result['status']=='measured':
            with output.open('x',encoding='utf8') as stream:
                json.dump(dict(result=result,sha=saved['sha'],checked=now.isoformat()),stream,allow_nan=False)
        return dict(day=path.stem,**result)
    return dict(status='caught_up')


class ShadowRefresh:
    def __init__(self, root, broker, market):
        self.root, self.broker, self.market = root, broker, market
        self.next_check = self.latest = None

    def __call__(self, next_open):
        now = utc_now()
        if parse_timestamp(next_open)-now < timedelta(minutes=45):
            return dict(status='reserved_for_entry')
        if self.next_check and now < self.next_check:
            return self.latest
        self.latest = dict(status='retry_pending')
        self.next_check = now + timedelta(minutes=10)
        config = self.root/'config'
        plan = json.loads((config/'cross_market_shadow_v1.json').read_text(encoding='utf8'))
        strategy = json.loads((config/'paper_trial_v1.json').read_text(encoding='utf8'))['strategy']
        path, saved = capture(plan,strategy,self.broker,self.market,self.root/'research_runs')
        pending = score_oldest(path.parent,plan,strategy,self.broker,self.market,now)
        r = saved['payload']['result']
        self.latest = dict(status='recorded',day=r['day'],target=r['target'],original=r['original'],
                           above50=r['above50'],sha=saved['sha'],evaluation=pending)
        try:
            self.latest['options'] = capture_options(self.root,self.market,saved,self.broker)
        except Exception as exc:
            self.latest['options'] = dict(error=type(exc).__name__)
        if pending['status'] != 'measured':
            self.next_check = now + timedelta(hours=1)
        return self.latest
