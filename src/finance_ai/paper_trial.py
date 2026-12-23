"""Small, account-reconciled prospective paper experiment with two virtual legs."""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_DOWN
import hashlib
import json
import math
from pathlib import Path
import uuid
import time
from zoneinfo import ZoneInfo

from .strategy_experiment import choose_target, digest, normalize_bars
from .timeutils import ensure_utc, isoformat, parse_timestamp, utc_now
from .trial_ledger import calculate_books,read_trial_snapshot,request_trial_stop

NY = ZoneInfo('America/New_York')
TERMINAL = {'filled','canceled','expired','rejected','local_expired'}


class TrialGateError(ValueError):
    pass


def _risk_value(record, field):
    """Missing or invalid amounts cannot establish available buying capacity."""
    try:
        raw = record[field]
        value = float(raw) if not isinstance(raw, bool) else math.nan
        return value if math.isfinite(value) else math.nan
    except (KeyError, TypeError, ValueError, OverflowError):
        return math.nan


def update_trial_order(connection, order: dict, observed_at: datetime) -> bool:
    client_id = order.get('client_order_id')
    row = connection.execute('SELECT * FROM paper_trial_orders WHERE client_order_id=?', (client_id,)).fetchone()
    if row is None:
        return False
    if order.get('symbol') != row['symbol'] or order.get('side') != row['side'] or not order.get('id'):
        raise ValueError('trial broker order identity mismatch')
    qty = float(order.get('filled_qty') or 0)
    price = float(order.get('filled_avg_price') or 0)
    if not math.isfinite(qty) or qty < float(row['filled_qty'])-1e-9 or qty < 0 or (qty and (not math.isfinite(price) or price<=0)):
        raise ValueError('invalid or regressed cumulative trial fill')
    if row['side']=='sell' and qty>float(row['quantity'])+1e-8:
        raise ValueError('trial sell filled beyond requested quantity')
    if row['side']=='buy' and qty*price>float(row['notional'])+.02:
        raise ValueError('trial buy filled beyond requested notional')
    raw=json.dumps(order,sort_keys=True,allow_nan=False)
    connection.execute('''UPDATE paper_trial_orders SET broker_order_id=?,status=?,filled_qty=?,
        filled_avg_price=?,filled_at=?,updated_at=?,raw_json=? WHERE client_order_id=?''',
        (order['id'],order['status'],qty,price or None,order.get('filled_at') or row['filled_at'] or
         (isoformat(observed_at) if qty else None),isoformat(observed_at),raw,client_id))
    connection.execute('''INSERT OR IGNORE INTO paper_trial_order_updates
        (payload_hash,client_order_id,observed_at,raw_json) VALUES (?,?,?,?)''',
        (hashlib.sha256(raw.encode()).hexdigest(),client_id,isoformat(observed_at),raw))
    return True


def validate_trial_plan(plan: dict) -> None:
    strategy=plan['strategy']
    if (strategy['kind']!='momentum' or strategy['lookback']!=126 or strategy['rebalance_sessions']!=21
            or strategy['symbols']!=['SPY','QQQ','EFA','EEM','IEF','TLT','GLD','DBC']
            or plan['benchmark']!='SPY' or plan['historical_feed']!='sip' or plan['enabled_by_default']):
        raise ValueError('unsupported frozen exploratory trial plan')
    for field in ('initial_cash_each_leg','max_buy_notional','strategy_loss_stop_dollars',
                  'max_quote_age_seconds','max_spread_bps','max_mark_skew_seconds'):
        if not math.isfinite(float(plan[field])) or plan[field]<=0:
            raise ValueError(f'invalid trial limit: {field}')
    if not 0<=plan['cost_bps_each_fill']<100 or not 1<=plan['evaluation_sessions']<=252:
        raise ValueError('invalid trial cost or duration')
    if not 0<=plan['entry_window_start_minutes_after_open']<plan['entry_window_end_minutes_after_open']<=60:
        raise ValueError('invalid trial entry window')
    if plan['max_order_submissions_per_session']!=4 or plan['max_buy_notional']>150 or plan['initial_cash_each_leg']>100:
        raise ValueError('trial exceeds exploratory exposure limits')


class ProspectivePaperTrial:
    def __init__(self, database, executor, historical_data, plan: dict):
        validate_trial_plan(plan)
        if executor.broker.BASE_URL!='https://paper-api.alpaca.markets' or historical_data.feed!='sip':
            raise ValueError('trial requires paper broker and declared historical feed')
        self.database,self.executor,self.broker,self.history=database,executor,executor.broker,historical_data
        self.market=executor.market_data
        self.plan,self.plan_hash,self.trial_id=plan,digest(plan),plan['trial_id']

    def state(self):
        with self.database.connect() as c:
            row=c.execute('SELECT * FROM paper_trials WHERE trial_id=?',(self.trial_id,)).fetchone()
        if row and row['plan_hash']!=self.plan_hash:
            raise ValueError('armed trial plan changed; a new trial identity is required')
        return dict(row) if row else None

    def orders(self):
        with self.database.connect() as c:
            return [dict(r) for r in c.execute('SELECT * FROM paper_trial_orders WHERE trial_id=? ORDER BY created_at,client_order_id',(self.trial_id,))]

    def books(self):
        return calculate_books(self.plan,self.orders())

    def preview(self, now: datetime | None=None, *, persist: bool=True, observed_at: datetime | None=None):
        current=ensure_utc(now or utc_now())
        observed=ensure_utc(observed_at or current)
        today=current.astimezone(NY).date()
        calendar=self.broker.calendar((today-timedelta(days=400)).isoformat(),today.isoformat())
        prior=sorted(row['date'] for row in calendar if row['date']<today.isoformat())
        if len(prior)<127:
            raise ValueError('calendar lacks 127 prior sessions')
        signal_session=prior[-1]
        with self.database.connect() as c:
            cached=c.execute('SELECT * FROM paper_trial_signals WHERE trial_id=? AND signal_session=?',
                             (self.trial_id,signal_session)).fetchone()
        if cached:
            evidence=json.loads(cached['evidence_json'])
            if (cached['plan_hash'] != self.plan_hash or digest(evidence) != cached['manifest_hash']
                    or evidence['plan_hash'] != self.plan_hash or evidence['signal_session'] != signal_session
                    or evidence['target'] != cached['target']):
                raise ValueError('trial signal policy or evidence mismatch')
            return {'target':cached['target'],'signal_session':signal_session,'manifest_hash':cached['manifest_hash']}
        start=(today-timedelta(days=400)).isoformat()
        end=datetime.combine(today,datetime.min.time(),tzinfo=NY)
        if observed_at is not None:
            last_close = next(row['close'] for row in calendar if row['date'] == signal_session)
            closed_at = datetime.fromisoformat(signal_session+'T'+last_close).replace(tzinfo=NY)
            if observed < closed_at + timedelta(minutes=16):
                raise TrialGateError('previous regular-session close is still settling')
            end = min(end, observed-timedelta(minutes=16))
        symbols = self.plan['strategy']['symbols']
        batch = getattr(self.history, 'daily_bars_batch', None)
        raw = (batch(symbols, start, end.isoformat()) if batch else
               {symbol: self.history.daily_bars(symbol, start, end.isoformat()) for symbol in symbols})
        dataset = {symbol: [bar for bar in raw[symbol]
                            if parse_timestamp(bar['t']).astimezone(NY).date() < today]
                   for symbol in symbols}
        _,prices=normalize_bars(dataset,self.plan['strategy']['symbols'],self.plan['benchmark'])
        required=prior[-127:]
        for symbol in prices:
            if any(day not in prices[symbol] for day in required):
                raise ValueError(f'{symbol}: incomplete prior-session signal coverage')
        history={symbol:[prices[symbol][day]['c'] for day in required] for symbol in prices}
        target=choose_target(history,self.plan['strategy'])
        evidence={'plan_hash':self.plan_hash,'signal_session':signal_session,'required_sessions':required,
                  'bars':dataset,'calendar':calendar,'feed':'sip','created_at':isoformat(observed),'target':target}
        manifest=digest(evidence)
        if persist:
            with self.database.connect() as c:
                c.execute('''INSERT OR IGNORE INTO paper_trial_signals
                    (trial_id,signal_session,plan_hash,target,manifest_hash,evidence_json) VALUES (?,?,?,?,?,?)''',
                    (self.trial_id,signal_session,self.plan_hash,target,manifest,json.dumps(evidence,sort_keys=True)))
        return {'target':target,'signal_session':signal_session,'manifest_hash':manifest}

    def entry_preflight(self):
        """Inspect the first-entry inputs after hours without recording a signal or order."""
        state = self.state()
        clock = self.broker.clock()
        if clock.get('is_open'):
            return {'status': 'market_open'}
        if not state or state['status'] != 'armed' or state['first_session'] is not None:
            return {'status': 'not_awaiting_first_entry'}
        observed = parse_timestamp(clock.get('timestamp'))
        next_open = parse_timestamp(clock.get('next_open'))
        if observed is None or next_open is None or next_open <= observed:
            raise ValueError('Broker returned an invalid closed-session clock')
        preview = self.preview(next_open, persist=False, observed_at=observed)
        # A close may be delayed or absent if the service is called before the
        # last completed session's data are ready. The preview's coverage checks apply.
        account = self.broker.account()
        target = preview['target']
        legs = [self.plan['benchmark']] + ([target] if target else [])
        symbols = set(legs)
        assets = {symbol: self.broker.asset(symbol) for symbol in sorted(symbols)}
        orders = self.broker.open_orders()
        positions = self.broker.positions()
        trial_orders = self.orders()
        initial_notional = self._entry_notional(self.plan['initial_cash_each_leg'])
        largest_symbol_notional = max(legs.count(symbol) for symbol in symbols) * initial_notional
        with self.database.connect() as connection:
            hold = connection.execute(
                'SELECT frozen, reason FROM execution_control WHERE id=1'
            ).fetchone()
        frozen = bool(hold and hold['frozen'])
        hold_type = None
        if frozen:
            hold_type = ('provider_health' if hold['reason']=='official provider health failure'
                         else 'other_execution_hold')
        equity = _risk_value(account, 'equity')
        prior_equity = _risk_value(account, 'last_equity')
        buying_power = _risk_value(account, 'buying_power')
        checks = {
            'account_matches': hashlib.sha256(str(account['id']).encode()).hexdigest() == state['account_hash'],
            'account_active': account['status'] == 'ACTIVE' and not (
                account.get('account_blocked') or account.get('trading_blocked')),
            'execution_enabled': self.executor.armed and not self.executor.kill_switch and not frozen,
            'account_usd': account.get('currency') == 'USD',
            'within_daily_loss_limit': (math.isfinite(equity-prior_equity) and
                                        equity-prior_equity > -self.executor.limits.max_daily_loss),
            'buying_power_sufficient': math.isfinite(buying_power) and buying_power >= len(legs) * initial_notional,
            'order_and_position_limits_sufficient': (
                initial_notional <= self.executor.limits.max_order_notional
                and largest_symbol_notional <= self.executor.limits.max_position_notional
            ),
            'candidate_assets_fractionable': all(asset.get('tradable') and asset.get('fractionable')
                                                 for asset in assets.values()),
            'no_existing_candidate_exposure': not any(row['symbol'] in symbols for row in [*orders, *positions]),
            'no_unresolved_trial_orders': not any(row['status'] not in TERMINAL for row in trial_orders),
        }
        return {'status': 'preflight_passed' if all(checks.values()) else 'preflight_blocked',
                'next_open': isoformat(next_open), 'target': target, 'signal_session': preview['signal_session'],
                'execution': {'armed': self.executor.armed, 'kill_switch': self.executor.kill_switch,
                              'hold': hold_type},
                'checks': checks, 'live_quote_check': 'pending_entry_window'}

    def _entry_notional(self, cash):
        return math.floor(min(cash / (1 + self.plan['cost_bps_each_fill'] / 10000),
                              self.plan['max_buy_notional']) * 100) / 100

    def _reserve(self, symbols, now):
        books=self.books()
        owned={}
        for book in books.values():
            for symbol,qty in book['positions'].items(): owned[symbol]=owned.get(symbol,0)+qty
        actual={p['symbol']:float(p['qty']) for p in self.broker.positions()}
        with self.database.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            for symbol in set(symbols):
                if abs(actual.get(symbol,0)-owned.get(symbol,0))>1e-6:
                    raise ValueError(f'{symbol}: non-trial position prevents reservation')
                if c.execute("SELECT 1 FROM order_intents WHERE symbol=? AND status IN ('approved','submitted','partially_filled') LIMIT 1",(symbol,)).fetchone():
                    raise ValueError(f'{symbol}: event order prevents reservation')
                row=c.execute('SELECT trial_id FROM paper_trial_reservations WHERE symbol=?',(symbol,)).fetchone()
                if row and row['trial_id']!=self.trial_id:
                    raise ValueError('symbol reserved by another trial')
                c.execute('INSERT OR IGNORE INTO paper_trial_reservations(symbol,trial_id,reserved_at) VALUES (?,?,?)',
                          (symbol,self.trial_id,isoformat(now)))

    def arm(self, now: datetime | None=None):
        current=ensure_utc(now or utc_now())
        if not self.executor.armed or self.executor.kill_switch or self.database.execution_frozen():
            raise ValueError('global paper execution is not ready')
        account=self.broker.account()
        if account.get('status')!='ACTIVE' or account.get('account_blocked') or account.get('trading_blocked') or account.get('currency','USD')!='USD':
            raise ValueError('paper account is not eligible')
        account_hash=hashlib.sha256(str(account['id']).encode()).hexdigest()
        signal=self.preview(current)
        prior=self.state()
        if prior:
            if prior['account_hash']!=account_hash or prior['status'] not in ('armed','stopping'):
                raise ValueError('trial cannot be silently restarted or moved to another account')
            return {'status':prior['status'],**signal}
        with self.database.connect() as c:
            c.execute('INSERT INTO paper_trials(trial_id,plan_hash,plan_json,account_hash,armed_at,status) VALUES (?,?,?,?,?,?)',
                      (self.trial_id,self.plan_hash,json.dumps(self.plan,sort_keys=True),account_hash,isoformat(current),'armed'))
        try:
            self._reserve([s for s in (self.plan['benchmark'],signal['target']) if s],current)
        except Exception:
            with self.database.connect() as c:
                c.execute('DELETE FROM paper_trials WHERE trial_id=?',(self.trial_id,))
            raise
        return {'status':'armed','cash_each_leg':self.plan['initial_cash_each_leg'],**signal}

    def request_stop(self, reason='requested_stop'):
        return request_trial_stop(self.database,self.trial_id,reason)

    def _sync(self, current):
        for row in self.orders():
            if row['status'] in TERMINAL:
                continue
            order=self.broker.order_by_client_id(row['client_order_id'])
            if order:
                with self.database.connect() as c:
                    update_trial_order(c,order,current)

    def _clock_time(self,current):
        if getattr(self,'_fixed_clock',False):
            return current
        elapsed = time.monotonic() - self._cycle_wall
        projected = current + timedelta(seconds=elapsed)
        observed = utc_now()
        if abs((observed - projected).total_seconds()) > 2:
            raise TrialGateError('system clock discontinuity during trial checks')
        return max(observed, projected)

    def _quote(self,symbol,current):
        bid,ask,stamp = self._validated_quote(symbol,current)
        return (bid+ask)/2,stamp

    def _validated_quote(self,symbol,current):
        bid,ask,stamp=self.market.latest_quote(symbol)
        reference=self._clock_time(current)
        age=(reference-ensure_utc(stamp)).total_seconds()
        if not all(math.isfinite(v) and v>0 for v in (bid,ask)) or ask<bid:
            raise TrialGateError(f'{symbol} trial quote has invalid bid or ask')
        if age<0:
            raise TrialGateError(f'{symbol} trial quote is future dated')
        if not 0<=age<=self.plan['max_quote_age_seconds']:
            raise TrialGateError(f'{symbol} trial quote is stale')
        if (ask-bid)/((ask+bid)/2)*10000>self.plan['max_spread_bps']:
            raise TrialGateError(f'{symbol} trial quote spread exceeds limit')
        return bid,ask,stamp

    def _require_fresh(self, stamps, reference):
        for stamp in stamps:
            age = (reference-ensure_utc(stamp)).total_seconds()
            if not 0 <= age <= self.plan['max_quote_age_seconds']:
                raise TrialGateError('trial quote expired during checks')

    def _mark(self,current,session):
        books=self.books()
        quotes={symbol:self._quote(symbol,current) for book in books.values() for symbol in book['positions']}
        observed = self._clock_time(current)
        self._require_fresh((stamp for _,stamp in quotes.values()), observed)
        if quotes and (max(stamp for _,stamp in quotes.values())-min(stamp for _,stamp in quotes.values())).total_seconds()>self.plan['max_mark_skew_seconds']:
            raise TrialGateError('trial mark timestamps are not aligned closely enough')
        marks={leg:book['cash']+sum(qty*quotes[symbol][0] for symbol,qty in book['positions'].items()) for leg,book in books.items()}
        with self.database.connect() as c:
            c.execute('''INSERT INTO paper_trial_marks(trial_id,observed_at,execution_session,strategy_equity,control_equity,payload_json)
                VALUES (?,?,?,?,?,?)''',(self.trial_id,isoformat(observed),session,marks['strategy'],marks['control'],
                    json.dumps({'books':books,'quotes':{s:{'mid':v,'observed_at':isoformat(t)} for s,(v,t) in quotes.items()}},sort_keys=True)))
        return marks

    def _stop_exit(self,leg,symbol,session,current,quantity):
        with self.database.connect() as c:
            prior = c.execute('''SELECT * FROM paper_trial_orders WHERE trial_id=? AND leg=?
                AND symbol=? AND side='sell' AND execution_session=? ORDER BY rowid DESC LIMIT 1''',
                (self.trial_id,leg,symbol,session)).fetchone()
        predecessor = None
        if prior and prior['status']!='local_expired':
            if prior['status'] not in ('canceled','expired') or not prior['broker_order_id']:
                raise TrialGateError('prior exit requires reconciliation')
            predecessor = prior['client_order_id']
        return self._plan_order(leg,symbol,'sell',session,current,quantity=quantity,remainder_of=predecessor)

    def _verify_exit_remainder(self,row):
        # Recheck even when resuming an unsent remainder after a failed gate.
        symbol = row['symbol']
        with self.database.connect() as c:
            prior = c.execute('''SELECT * FROM paper_trial_orders WHERE trial_id=? AND leg=?
                AND symbol=? AND side='sell' AND execution_session=? AND client_order_id!=?
                ORDER BY rowid DESC LIMIT 1''',(self.trial_id,row['leg'],symbol,
                row['execution_session'],row['client_order_id'])).fetchone()
        if prior:
            predecessor = prior['client_order_id']
            if (prior['status'] not in ('canceled','expired') or not prior['broker_order_id']
                    or float(row['quantity'])>float(prior['quantity'])-prior['filled_qty']+1e-8):
                raise TrialGateError('unverified remaining exit quantity')
            remote = self.broker.order_by_client_id(predecessor)
            if (not remote or remote.get('id')!=prior['broker_order_id']
                    or remote.get('client_order_id')!=predecessor or remote.get('symbol')!=symbol
                    or remote.get('side')!='sell' or remote.get('status')!=prior['status']
                    or float(remote.get('filled_qty','nan'))!=prior['filled_qty']
                    or any(o.get('symbol')==symbol for o in self.broker.open_orders())):
                raise TrialGateError('previous exit cancellation or quantity unconfirmed')

    def _plan_order(self,leg,symbol,side,session,current,notional=None,quantity=None,*,remainder_of=None):
        identity = f'{self.plan_hash}:{leg}:{symbol}:{side}:{session}'
        if remainder_of:
            if side!='sell' or self.state()['status']!='stopping':
                raise TrialGateError('remainder only allowed for stop exits')
            identity += ':remaining:'+remainder_of
        key='pt-'+hashlib.sha256(identity.encode()).hexdigest()[:40]
        with self.database.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            existing=c.execute('SELECT * FROM paper_trial_orders WHERE client_order_id=?',(key,)).fetchone()
            if existing:
                return dict(existing)
            count=c.execute('SELECT COUNT(*) FROM paper_trial_orders WHERE trial_id=? AND execution_session=?',(self.trial_id,session)).fetchone()[0]
            if count>=self.plan['max_order_submissions_per_session']:
                raise TrialGateError('trial session order cap reached')
            c.execute('''INSERT INTO paper_trial_orders(client_order_id,trial_id,leg,execution_session,symbol,side,
                notional,quantity,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,'planned',?,?)''',
                (key,self.trial_id,leg,session,symbol,side,notional,quantity,isoformat(current),isoformat(current)))
            return dict(c.execute('SELECT * FROM paper_trial_orders WHERE client_order_id=?',(key,)).fetchone())

    def _claim_submission(self, row, current, stamps, quote):
        """Claim only a never-submitted intent after the last network checks."""
        with self.database.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            lease = c.execute('SELECT owner,expires_at FROM paper_trial_leases WHERE trial_id=?',
                              (self.trial_id,)).fetchone()
            state = c.execute('SELECT status FROM paper_trials WHERE trial_id=?', (self.trial_id,)).fetchone()
            frozen = c.execute('SELECT frozen FROM execution_control WHERE id=1').fetchone()
            if (not self.executor.armed or self.executor.kill_switch or (frozen and frozen[0])
                    or not state or state[0] not in ('armed','stopping')
                    or (row['side']=='buy' and state[0]!='armed')):
                raise TrialGateError('execution blocked during trial checks')
            if row['side']=='buy':
                decision = c.execute("""SELECT d.target,d.signal_session,s.evidence_json,s.manifest_hash
                    FROM paper_trial_decisions d JOIN paper_trial_signals s
                    ON s.trial_id=d.trial_id AND s.signal_session=d.signal_session
                    WHERE d.trial_id=? AND d.execution_session=? AND d.status='planned'""",
                    (self.trial_id,row['execution_session'])).fetchone()
                if not decision:
                    raise ValueError('trial entry missing decision or signal')
                evidence = json.loads(decision['evidence_json'])
                expected = decision['target'] if row['leg']=='strategy' else self.plan['benchmark']
                if (digest(evidence)!=decision['manifest_hash'] or evidence['plan_hash']!=self.plan_hash
                        or evidence['signal_session']!=decision['signal_session']
                        or evidence['target']!=decision['target'] or expected!=row['symbol']):
                    raise ValueError('trial order differs from signal evidence')
            reference = self._clock_time(current)
            self._require_fresh(stamps, reference)
            if not lease or lease['owner']!=self._lease_owner or parse_timestamp(lease['expires_at'])<=reference:
                raise TrialGateError('trial lease lost during checks')
            if state[0]!='stopping':
                minute = (reference-self._session_open).total_seconds()/60
                if not self.plan['entry_window_start_minutes_after_open']<=minute<=self.plan['entry_window_end_minutes_after_open']:
                    raise TrialGateError('trial window closed during checks')
            # A stop can need the same sale ID as an earlier rebalance that
            # expired locally. Never reuse an ID with evidence of submission.
            expected_status = 'planned'
            if state[0]=='stopping' and row['side']=='sell' and row['status']=='local_expired':
                expected_status = 'local_expired'
            claim = c.execute("""UPDATE paper_trial_orders SET status='submitting',updated_at=?
                WHERE client_order_id=? AND trial_id=? AND status=? AND broker_order_id IS NULL
                AND filled_qty=0 AND filled_at IS NULL AND raw_json IS NULL
                AND NOT EXISTS (SELECT 1 FROM paper_trial_quotes q
                                WHERE q.client_order_id=paper_trial_orders.client_order_id)
                AND NOT EXISTS (SELECT 1 FROM paper_trial_order_updates u
                                WHERE u.client_order_id=paper_trial_orders.client_order_id)
                AND leg=? AND execution_session=? AND symbol=? AND side=? AND notional IS ? AND quantity IS ?""",
                (isoformat(reference), row['client_order_id'], self.trial_id, expected_status, row['leg'], row['execution_session'],
                 row['symbol'], row['side'], row['notional'], row['quantity']))
            if claim.rowcount != 1:
                raise TrialGateError('trial intent changed or already claimed')
            bid,ask,stamp = quote
            c.execute('''INSERT INTO paper_trial_quotes
                (client_order_id,bid,ask,quoted_at,claimed_at,feed) VALUES (?,?,?,?,?,?)''',
                (row['client_order_id'],bid,ask,isoformat(stamp),isoformat(reference),
                 str(getattr(self.market,'feed','unknown'))))

        return reference, parse_timestamp(lease['expires_at']), state[0]

    def _release_unsent(self, row, claimed):
        """Only this dispatch can prove its own broker call has not started."""
        with self.database.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            changed = c.execute("""UPDATE paper_trial_orders SET status=?
                WHERE trial_id=? AND client_order_id=? AND status='submitting'
                AND updated_at=? AND broker_order_id IS NULL AND filled_qty=0
                AND raw_json IS NULL AND filled_at IS NULL
                AND NOT EXISTS (SELECT 1 FROM paper_trial_order_updates WHERE client_order_id=?)
                AND EXISTS (SELECT 1 FROM paper_trial_leases WHERE trial_id=? AND owner=?)""",
                (row['status'], self.trial_id, row['client_order_id'], isoformat(claimed),
                 row['client_order_id'], self.trial_id, self._lease_owner))
            if changed.rowcount != 1:
                raise TrialGateError('cannot release changed trial claim')
            removed = c.execute("DELETE FROM paper_trial_quotes WHERE client_order_id=? AND claimed_at=?",
                                (row['client_order_id'], isoformat(claimed)))
            if removed.rowcount != 1:
                raise TrialGateError('cannot release changed trial quote')

    def _dispatch(self,row,current):
        if self.broker.BASE_URL!='https://paper-api.alpaca.markets':
            raise ValueError('trial broker endpoint changed after initialization')
        existing=self.broker.order_by_client_id(row['client_order_id'])
        if existing:
            with self.database.connect() as c: update_trial_order(c,existing,current)
            return
        if not self.executor.armed or self.executor.kill_switch or self.database.execution_frozen():
            raise TrialGateError('global paper execution is blocked')
        with self.database.connect() as c:
            lease=c.execute('SELECT owner,expires_at FROM paper_trial_leases WHERE trial_id=?',(self.trial_id,)).fetchone()
        if not lease or lease['owner']!=getattr(self,'_lease_owner',None) or parse_timestamp(lease['expires_at'])<=self._clock_time(current):
            raise ValueError('trial execution lease expired or changed owner')
        submission_clock = self.broker.clock()
        if submission_clock.get('is_open') is not True:
            raise TrialGateError('market closed before trial submission')
        reference=self._clock_time(current)
        broker_time = parse_timestamp(submission_clock.get('timestamp'))
        if broker_time is None or abs((reference-broker_time).total_seconds()) > 30:
            raise TrialGateError('broker clock missing or stale before trial submission')
        if row['execution_session']!=reference.astimezone(NY).date().isoformat():
            raise TrialGateError('trial order belongs to a different execution session')
        if row['side']=='buy' or self.state()['status']!='stopping':
            minute=(reference-self._session_open).total_seconds()/60
            if not self.plan['entry_window_start_minutes_after_open']<=minute<=self.plan['entry_window_end_minutes_after_open']:
                raise TrialGateError('trial entry window ended before submission')
        account=self.broker.account()
        if account.get('status')!='ACTIVE' or account.get('account_blocked') or account.get('trading_blocked'):
            raise TrialGateError('paper account is blocked')
        trial_state=self.state()
        if row['side']=='buy' and trial_state['status']!='armed':
            raise TrialGateError('trial stop requested before entry submission')
        if hashlib.sha256(str(account['id']).encode()).hexdigest()!=trial_state['account_hash']:
            raise ValueError('trial account identity changed')
        if row['side']=='buy':
            if account.get('currency') != 'USD':
                raise TrialGateError('trial entry requires a USD account')
            power = _risk_value(account, 'buying_power')
            if not (0 < row['notional'] <= min(self.plan['max_buy_notional'],self.executor.limits.max_order_notional)
                    and row['notional'] <= power):
                raise TrialGateError('trial entry exceeds paper budget or buying power')
            change = _risk_value(account, 'equity') - _risk_value(account, 'last_equity')
            if not math.isfinite(change):
                raise TrialGateError('daily paper loss cannot be verified')
            if change<=-self.executor.limits.max_daily_loss:
                raise TrialGateError('global daily paper loss limit reached')
            positions=self.broker.positions()
            current_value=sum(abs(_risk_value(p, 'market_value')) for p in positions if p['symbol']==row['symbol'])
            if not math.isfinite(current_value):
                raise TrialGateError('paper position value cannot be verified')
            if current_value+row['notional']>self.executor.limits.max_position_notional:
                raise TrialGateError('global paper position limit reached')
        if row['side']=='sell' and trial_state['status']=='stopping':
            self._verify_exit_remainder(row)
        asset=self.broker.asset(row['symbol'])
        if not asset.get('tradable') or not asset.get('fractionable'):
            raise TrialGateError('trial requires a tradable fractional asset')
        self._reserve([row['symbol']],current)
        stamps = []
        if row['side'] == 'buy' and trial_state['first_session'] is None:
            stamps.extend(self._check_initial_pair(row, current, power))
        quote = self._validated_quote(row['symbol'],current)
        stamps.append(quote[2])
        if row['side']=='sell':
            available=self.books()[row['leg']]['positions'].get(row['symbol'],0)
            if float(row['quantity'])>available+1e-8:
                raise ValueError('trial exit exceeds owned leg quantity')
        claimed, expires, status = self._claim_submission(row, current, stamps, quote)
        # A slow commit or host suspension can invalidate the final quote.
        # Never release a claim once a broker submission has been attempted.
        try:
            reference = self._clock_time(current)
            self._require_fresh(stamps, reference)
            if reference >= expires:
                raise TrialGateError('trial lease expired before dispatch')
            # Stop exits bypass the entry window but still require a regular session.
            if not self._session_open <= reference < self._session_close:
                raise TrialGateError('outside regular session before dispatch')
            if status != 'stopping':
                minute = (reference-self._session_open).total_seconds()/60
                if not self.plan['entry_window_start_minutes_after_open'] <= minute <= self.plan['entry_window_end_minutes_after_open']:
                    raise TrialGateError('trial window closed before dispatch')
        except TrialGateError:
            self._release_unsent(row, claimed)
            raise
        try:
            if row['side']=='buy':
                order=self.broker.submit_market_notional(row['symbol'],'buy',row['notional'],row['client_order_id'])
            else:
                order=self.broker.submit_market_quantity(row['symbol'],'sell',row['quantity'],row['client_order_id'])
            with self.database.connect() as c: update_trial_order(c,order,current)
        except Exception:
            # POST may have succeeded. Reconcile only by the original ID.
            with self.database.connect() as c:
                c.execute("UPDATE paper_trial_orders SET status='unknown',updated_at=? WHERE client_order_id=? AND status='submitting' AND broker_order_id IS NULL",(isoformat(current),row['client_order_id']))
            raise

    def _check_initial_pair(self, order, current, buying_power):
        # A first entry should not begin with a known-invalid counterpart.
        # The second submission still runs the usual checks independently.
        books = self.books()
        if any(book['positions'] for book in books.values()):
            return []
        with self.database.connect() as connection:
            decision = connection.execute(
                '''SELECT target FROM paper_trial_decisions WHERE trial_id=? AND execution_session=?''',
                (self.trial_id, order['execution_session']),
            ).fetchone()
        if decision is None:
            raise ValueError('First-entry order has no stored trial decision')
        targets = {'strategy': decision['target'], 'control': self.plan['benchmark']}
        if targets[order['leg']] != order['symbol']:
            raise ValueError('initial order differs from signal evidence')
        required = {}
        for leg, symbol in targets.items():
            if symbol is None:
                continue
            amount = order['notional'] if leg == order['leg'] else self._entry_notional(books[leg]['cash'])
            if not 1 <= amount <= self.executor.limits.max_order_notional:
                raise TrialGateError('initial pair exceeds paper order limits')
            required[symbol] = required.get(symbol, 0) + amount
        if sum(required.values()) > buying_power:
            raise TrialGateError('insufficient buying power for initial pair')
        if max(required.values()) > self.executor.limits.max_position_notional:
            raise TrialGateError('combined initial position exceeds paper limit')
        counterparts = set(required) - {order['symbol']}
        stamps = []
        for symbol in sorted(counterparts):
            asset = self.broker.asset(symbol)
            if not asset.get('tradable') or not asset.get('fractionable'):
                raise TrialGateError(f'{symbol} trial counterpart is not tradable and fractional')
            stamps.append(self._quote(symbol, current)[1])
        return stamps

    def _expire_local(self, row, current):
        with self.database.connect() as c:
            # A suspended cycle can resume after its lease was taken over.
            # Never expire an order already claimed for broker submission.
            c.execute('BEGIN IMMEDIATE')
            reference = isoformat(self._clock_time(current))
            expired = c.execute("""UPDATE paper_trial_orders SET status='local_expired',updated_at=?
                WHERE trial_id=? AND client_order_id=? AND execution_session=?
                AND status='planned' AND broker_order_id IS NULL AND filled_qty=0
                AND NOT EXISTS (SELECT 1 FROM paper_trial_quotes WHERE client_order_id=?)
                AND EXISTS (SELECT 1 FROM paper_trial_leases
                            WHERE trial_id=? AND owner=? AND expires_at>?)""",
                (reference,self.trial_id,row['client_order_id'],row['execution_session'],
                 row['client_order_id'],self.trial_id,self._lease_owner,reference))
            if expired.rowcount != 1:
                raise TrialGateError('cannot expire a changed order or an expired trial lease')
            c.execute("UPDATE paper_trial_decisions SET status='missed_window' WHERE trial_id=? AND execution_session=? AND status='planned'",(self.trial_id,row['execution_session']))

    def run_once(self, now: datetime | None=None):
        current=ensure_utc(now or utc_now())
        self._fixed_clock=now is not None
        self._cycle_wall=time.monotonic()
        state=self.state()
        if not state or state['status'] not in ('armed','stopping'):
            return {'status':state['status'] if state else 'not_armed'}
        owner=uuid.uuid4().hex
        self._lease_owner=owner
        with self.database.connect() as c:
            cursor=c.execute('''INSERT INTO paper_trial_leases(trial_id,owner,expires_at) VALUES (?,?,?)
                ON CONFLICT(trial_id) DO UPDATE SET owner=excluded.owner,expires_at=excluded.expires_at
                WHERE paper_trial_leases.expires_at<=?''',
                (self.trial_id,owner,isoformat(current+timedelta(minutes=10)),isoformat(current)))
            if not cursor.rowcount: return {'status':'another_cycle_running'}
        try:
            try:
                result = self._run(current,state)
            except TrialGateError as exc:
                result = {'status':'risk_gate_blocked','reason':str(exc)}
            reasons = {
                'entry_window_elapsed':'Rebalance due when checked after the entry window',
                'missed_window':'Unsubmitted local order expired',
                'global_execution_blocked':'Shared execution disabled or frozen',
                'risk_gate_blocked':'Trial safety check blocked'
            }
            status = result['status']
            if status in reasons:
                # The gate itself can report a clock jump. Log the cycle start
                # without invoking the failed clock check a second time.
                stamp = isoformat(current)
                session = current.astimezone(NY).date().isoformat()
                with self.database.connect() as c:
                    c.execute('''INSERT INTO paper_trial_blocks
                        (trial_id,session,status,reason,first_seen,last_seen,cycles)
                        VALUES (?,?,?,?,?,?,1)
                        ON CONFLICT(trial_id,session,status,reason) DO UPDATE SET
                        last_seen=max(last_seen,excluded.last_seen),cycles=cycles+1''',
                        (self.trial_id,session,status,result.get('reason') or reasons[status],stamp,stamp))
            return result
        finally:
            with self.database.connect() as c:
                c.execute('DELETE FROM paper_trial_leases WHERE trial_id=? AND owner=?',(self.trial_id,owner))

    def _run(self,current,state):
        self._sync(current)
        clock=self.broker.clock()
        current=self._clock_time(current)
        self._cycle_wall=time.monotonic()
        clock_at=parse_timestamp(clock.get('timestamp'))
        if clock_at is None or abs((current-clock_at).total_seconds())>30:
            raise ValueError('broker clock is missing or stale')
        if not clock.get('is_open'):
            return {'status':'waiting_market_open','next_open':clock.get('next_open')}
        if not self.executor.armed or self.executor.kill_switch or self.database.execution_frozen():
            return {'status':'global_execution_blocked'}
        session=current.astimezone(NY).date().isoformat()
        calendar=self.broker.calendar((current.astimezone(NY).date()-timedelta(days=400)).isoformat(),session)
        day=next((row for row in calendar if row['date']==session),None)
        if not day: raise ValueError('broker clock and calendar disagree')
        opened=datetime.fromisoformat(session+'T'+day['open']).replace(tzinfo=NY)
        closed=datetime.fromisoformat(session+'T'+day['close']).replace(tzinfo=NY)
        if not opened<=current<closed:
            raise ValueError('broker open flag disagrees with calendar session hours')
        self._session_open=opened
        self._session_close=closed
        minute=(current-opened).total_seconds()/60
        in_window=self.plan['entry_window_start_minutes_after_open']<=minute<=self.plan['entry_window_end_minutes_after_open']
        pending=[row for row in self.orders() if row['status'] not in TERMINAL]
        # A locally planned second leg must not delay a stop on a filled leg.
        # Reconcile submitted orders separately, even when their broker ID is missing.
        local_buys = [r for r in pending if r['side']=='buy' and r['status']=='planned'
                      and r['broker_order_id'] is None]
        if local_buys and state['status']=='armed' and len(local_buys)==len(pending):
            if self.books()['strategy']['positions']:
                equity = self._mark(current,session)['strategy']
                if equity <= self.plan['initial_cash_each_leg']-self.plan['strategy_loss_stop_dollars']:
                    self.request_stop('loss_stop')
                    state = self.state()
        if local_buys and state['status']=='stopping':
            with self.database.connect() as c:
                c.execute('BEGIN IMMEDIATE')
                for buy in local_buys:
                    expired = c.execute("""UPDATE paper_trial_orders SET status='local_expired',updated_at=?
                        WHERE trial_id=? AND client_order_id=? AND status='planned' AND side='buy'
                        AND broker_order_id IS NULL AND filled_qty=0
                        AND NOT EXISTS (SELECT 1 FROM paper_trial_quotes WHERE client_order_id=?)
                        AND EXISTS (SELECT 1 FROM paper_trials WHERE trial_id=? AND status='stopping')
                        AND EXISTS (SELECT 1 FROM paper_trial_leases WHERE trial_id=? AND owner=? AND expires_at>?)""",
                        (isoformat(current),self.trial_id,buy['client_order_id'],buy['client_order_id'],
                         self.trial_id,self.trial_id,self._lease_owner,isoformat(self._clock_time(current))))
                    if expired.rowcount != 1:
                        raise TrialGateError('cannot retire a changed or claimed trial buy')
                    c.execute("""UPDATE paper_trial_decisions SET status='stopped'
                        WHERE trial_id=? AND execution_session=? AND status='planned'""",
                        (self.trial_id,buy['execution_session']))
            pending = [r for r in pending if r not in local_buys]
        for row in pending:
            if state['status']=='stopping' and row['broker_order_id'] and row['side']=='buy':
                self.broker.cancel_order(row['broker_order_id'])
                return {'status':'cancel_requested','client_order_id':row['client_order_id']}
            if row['broker_order_id'] is None and row['status'] in ('unknown','submitting'):
                # _sync already looked up the original ID. Absence is not proof of rejection.
                return {'status':'unresolved_order_waiting','client_order_id':row['client_order_id'],
                        'reason':'Waiting for broker confirmation. Check the original client order ID before any intervention.'}
            if row['broker_order_id'] is None and row['status']=='planned':
                # A stop can liquidate throughout the open session, including retries.
                stop_exit = state['status']=='stopping' and row['side']=='sell'
                if row['execution_session']!=session or (
                        not stop_exit and minute>self.plan['entry_window_end_minutes_after_open']):
                    self._expire_local(row, current)
                    return {'status':'missed_window','client_order_id':row['client_order_id']}
                if in_window or stop_exit:
                    self._dispatch(row,current)
                    return {'status':'order_recovered_or_submitted','client_order_id':row['client_order_id']}
                return {'status':'unresolved_order_waiting','client_order_id':row['client_order_id']}
        if pending: return {'status':'waiting_order_fills','orders':len(pending)}
        books=self.books()
        keep={self.plan['benchmark']}
        keep.update(symbol for book in books.values() for symbol in book['positions'])
        with self.database.connect() as c:
            # A timeout can leave an earlier plan without a local second order.
            # Only the latest decision can complete after all orders reconcile.
            c.execute("""UPDATE paper_trial_decisions SET status='superseded'
                WHERE trial_id=? AND status='planned' AND execution_session<
                (SELECT max(execution_session) FROM paper_trial_decisions WHERE trial_id=?)""",
                (self.trial_id,self.trial_id))
            keep.update(row[0] for row in c.execute("SELECT target FROM paper_trial_decisions WHERE trial_id=? AND status='planned' AND target IS NOT NULL",(self.trial_id,)))
            for reservation in c.execute('SELECT symbol FROM paper_trial_reservations WHERE trial_id=?',(self.trial_id,)).fetchall():
                if reservation['symbol'] not in keep:
                    c.execute('DELETE FROM paper_trial_reservations WHERE symbol=? AND trial_id=?',(reservation['symbol'],self.trial_id))
        first_fills=[parse_timestamp(row['filled_at']) for row in self.orders() if row['filled_qty'] and row['filled_at']]
        if first_fills and not state['first_session']:
            first=min(first_fills).astimezone(NY).date().isoformat()
            with self.database.connect() as c: c.execute('UPDATE paper_trials SET first_session=? WHERE trial_id=?',(first,self.trial_id))
            state['first_session']=first
        marks=self._mark(current,session)
        elapsed=sum(state['first_session']<=row['date']<session for row in calendar) if state['first_session'] else 0
        if state['status']=='armed' and (marks['strategy']<=self.plan['initial_cash_each_leg']-self.plan['strategy_loss_stop_dollars'] or elapsed>=self.plan['evaluation_sessions']):
            reason='loss_stop' if elapsed<self.plan['evaluation_sessions'] else 'evaluation_horizon_reached'
            self.request_stop(reason)
            state['status'],state['stop_reason']='stopping',reason
        if state['status']=='stopping':
            today = [r for r in self.orders() if r['execution_session']==session]
            attempted = {r['leg'] for r in today if r['side']=='sell'}
            remaining = self.plan['max_order_submissions_per_session']-len(today)
            # If the cap binds, give each leg an exit attempt before a repeat.
            legs = list(books)
            if remaining < sum(bool(b['positions']) for b in books.values()):
                legs.sort(key=lambda leg:leg in attempted)
            for leg in legs:
                for symbol,qty in books[leg]['positions'].items():
                    quantity=str(Decimal(str(qty)).quantize(Decimal('.000000001'),rounding=ROUND_DOWN))
                    row=self._stop_exit(leg,symbol,session,current,quantity)
                    self._dispatch(row,current)
                    return {'status':'liquidating','leg':leg,'symbol':symbol}
            status='completed' if state['stop_reason']=='evaluation_horizon_reached' else 'stopped'
            with self.database.connect() as c:
                c.execute('UPDATE paper_trials SET status=? WHERE trial_id=?',(status,self.trial_id))
                c.execute('DELETE FROM paper_trial_reservations WHERE trial_id=?',(self.trial_id,))
            return {'status':status,'equity':marks}
        # A decision is complete only after broker fills, including a cash target.
        with self.database.connect() as c:
            active=c.execute("SELECT * FROM paper_trial_decisions WHERE trial_id=? AND status='planned' ORDER BY execution_session DESC LIMIT 1",(self.trial_id,)).fetchone()
        if active:
            target=active['target']
            position=books['strategy']['positions']
            matched=(not position if target is None else set(position)=={target})
            if matched and books['control']['positions'].get(self.plan['benchmark'],0)>0:
                with self.database.connect() as c:
                    c.execute("UPDATE paper_trial_decisions SET status='completed' WHERE trial_id=? AND execution_session=?",(self.trial_id,active['execution_session']))
                    c.execute('UPDATE paper_trials SET last_rebalance_session=? WHERE trial_id=?',(active['execution_session'],self.trial_id))
                return {'status':'rebalance_completed','target':target,'equity':marks}
        since=sum(state['last_rebalance_session']<row['date']<=session for row in calendar) if state['last_rebalance_session'] else None
        if since is not None and since<self.plan['strategy']['rebalance_sessions']:
            return {'status':'monitoring','sessions_since_rebalance':since,'equity':marks}
        if not in_window:
            status = 'entry_window_elapsed' if minute>self.plan['entry_window_end_minutes_after_open'] else 'waiting_entry_window'
            return {'status':status,'equity':marks}
        signal=self.preview(current)
        with self.database.connect() as c:
            c.execute("INSERT OR IGNORE INTO paper_trial_decisions(trial_id,execution_session,signal_session,target,created_at,status) VALUES (?,?,?,?,?,'planned')",
                      (self.trial_id,session,signal['signal_session'],signal['target'],isoformat(current)))
            decision=c.execute('SELECT * FROM paper_trial_decisions WHERE trial_id=? AND execution_session=?',(self.trial_id,session)).fetchone()
        target=decision['target']
        self._reserve([symbol for symbol in (target,self.plan['benchmark']) if symbol],current)
        submitted=[]
        for leg,desired in (('strategy',target),('control',self.plan['benchmark'])):
            book=books[leg]
            for symbol,qty in book['positions'].items():
                if symbol!=desired:
                    quantity=str(Decimal(str(qty)).quantize(Decimal('.000000001'),rounding=ROUND_DOWN))
                    row=self._plan_order(leg,symbol,'sell',session,current,quantity=quantity)
                    self._dispatch(row,current)
                    return {'status':'rebalance_selling','symbol':symbol,'leg':leg}
            if desired and not book['positions']:
                notional=self._entry_notional(book['cash'])
                if notional<1: raise ValueError('trial has insufficient remaining cash for a fractional entry')
                row=self._plan_order(leg,desired,'buy',session,current,notional=notional)
                self._dispatch(row,current)
                submitted.append(row['client_order_id'])
        return {'status':'submitted' if submitted else 'cash_target','target':target,'orders':submitted}

    def report(self):
        return read_trial_snapshot(self.database,self.trial_id,self.plan_hash)['report']


def save_trial_status(directory: Path, report: dict, plan: dict) -> None:
    directory.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).read_bytes()
    source_hash=hashlib.sha256(source).hexdigest()
    declaration=directory/'declaration.json'
    if not declaration.exists():
        declaration.write_text(json.dumps({'recorded_at':utc_now().isoformat(),'plan_hash':digest(plan),
            'plan':plan,'engine_source_hash':source_hash},indent=2),encoding='utf-8')
        (directory/f'engine-{source_hash[:12]}.py').write_bytes(source)
    (directory/'status.json').write_text(json.dumps({'generated_at':utc_now().isoformat(),**report},indent=2),encoding='utf-8')
    lines=['# Prospective momentum paper trial','',f"Status: **{report['status']}**.",'',
           'Exploratory forward test. The original historical rejection remains unchanged.','',
           f"Virtual capital: ${plan['initial_cash_each_leg']} momentum + ${plan['initial_cash_each_leg']} SPY control.",
           f"Fixed rule: {plan['strategy']['lookback']}-session positive momentum; {plan['strategy']['rebalance_sessions']}-session rotation.",
           'Entries are permitted only 5–15 minutes after the regular market open.',
           f"The trial stops after {plan['evaluation_sessions']} completed sessions or its strategy loss stop; it does not restart itself.",'']
    if report.get('first_session'):
        lines += [f"First recognized fill session: {report['first_session']}.",f"Latest valuation: {report['latest_mark_at']}.",'']
    else:
        lines += ['No trial fills have been recorded yet. There is no prospective performance result.','']
    if 'books' in report:
        for leg,book in report['books'].items():
            lines.append(f"- {leg}: virtual cash ${book['cash']:.4f}; positions {book['positions']}; modeled costs ${book['modeled_cost']:.4f}.")
    lines += ['', 'Returns are paper price returns after modeled costs. Alpaca does not simulate dividends; economic total return is unverified.',
              'A short exploratory sample cannot establish persistent market outperformance.', '',f"Plan hash: `{digest(plan)}`.",'']
    (directory/'status.md').write_text('\n'.join(lines),encoding='utf-8')
