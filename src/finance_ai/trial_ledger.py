"""Read-only trial snapshots shared by execution reports and local monitoring."""
from __future__ import annotations

import json

from .strategy_experiment import digest
from .timeutils import parse_timestamp


def calculate_books(plan: dict, orders: list[dict]) -> dict:
    result={leg:{'cash':float(plan['initial_cash_each_leg']),'positions':{},'modeled_cost':0.0}
            for leg in ('strategy','control')}
    for order in orders:
        qty=float(order['filled_qty'])
        if not qty: continue
        book=result[order['leg']]
        value=qty*float(order['filled_avg_price'])
        cost=value*plan['cost_bps_each_fill']/10000
        sign=1 if order['side']=='buy' else -1
        book['cash']-=sign*value+cost
        book['modeled_cost']+=cost
        symbol=order['symbol']
        book['positions'][symbol]=book['positions'].get(symbol,0)+sign*qty
    for book in result.values():
        if book['cash']<-.02 or any(q< -1e-8 for q in book['positions'].values()):
            raise ValueError('trial ledger overspent cash or created a short position')
        book['positions']={s:q for s,q in book['positions'].items() if q>1e-8}
    return result


def read_trial_snapshot(database, trial_id: str, expected_plan_hash: str | None=None) -> dict:
    with database.connect() as c:
        c.execute('BEGIN')
        row=c.execute('SELECT * FROM paper_trials WHERE trial_id=?',(trial_id,)).fetchone()
        if not row: return {'report':{'status':'not_armed'},'orders':[],'marks':[],'signal':None,'decision':None,'plan':None}
        state=dict(row)
        plan=json.loads(state['plan_json'])
        if digest(plan)!=state['plan_hash'] or (expected_plan_hash and state['plan_hash']!=expected_plan_hash):
            raise ValueError('armed trial plan changed; a new trial identity is required')
        orders=[dict(r) for r in c.execute('SELECT * FROM paper_trial_orders WHERE trial_id=? ORDER BY created_at,client_order_id',(trial_id,))]
        marks=[dict(r) for r in c.execute('SELECT observed_at,execution_session,strategy_equity,control_equity FROM paper_trial_marks WHERE trial_id=? ORDER BY observed_at,id',(trial_id,))]
        signal=c.execute('SELECT signal_session,target,manifest_hash FROM paper_trial_signals WHERE trial_id=? AND plan_hash=? ORDER BY signal_session DESC LIMIT 1',(trial_id,state['plan_hash'])).fetchone()
        decision=c.execute('SELECT execution_session,signal_session,target,status FROM paper_trial_decisions WHERE trial_id=? ORDER BY execution_session DESC LIMIT 1',(trial_id,)).fetchone()
        first_completed=c.execute(
            """SELECT execution_session,target,created_at FROM paper_trial_decisions
               WHERE trial_id=? AND status='completed' ORDER BY execution_session LIMIT 1""",
            (trial_id,),
        ).fetchone()
        control=c.execute('SELECT frozen,reason,updated_at FROM execution_control WHERE id=1').fetchone()
    budget=plan['initial_cash_each_leg']
    latest=marks[-1] if marks else None
    fills = [(order, parse_timestamp(order['filled_at'])) for order in orders if order['filled_qty'] > 0]
    starts = {leg: [stamp for order, stamp in fills if stamp and order['leg'] == leg and order['side'] == 'buy']
              for leg in ('strategy', 'control')}
    comparison_marks = []
    comparison_status = 'awaiting_matched_entry' if fills else 'awaiting_fills'
    if first_completed:
        required_legs = ['strategy', 'control'] if first_completed['target'] else ['control']
        selected_symbols = {'strategy': first_completed['target'], 'control': plan['benchmark']}
        leg_starts = [
            min((stamp for order, stamp in fills if stamp and order['leg'] == leg
                 and order['side'] == 'buy' and order['symbol'] == selected_symbols[leg]
                 and order['execution_session'] <= first_completed['execution_session']), default=None)
            for leg in required_legs
        ]
        if all(leg_starts):
            comparison_start = max(*leg_starts, parse_timestamp(first_completed['created_at']))
            comparison_marks = [
                mark for mark in marks if mark['execution_session'] >= first_completed['execution_session']
                and parse_timestamp(mark['observed_at']) >= comparison_start
            ]
            valued = latest is not None and all(
                stamp and parse_timestamp(latest['observed_at']) >= stamp for _, stamp in fills
            )
            comparison_status = 'measured' if comparison_marks and valued else 'awaiting_valuation'
    measured = comparison_status == 'measured'
    returns={leg:latest[leg+'_equity']/budget-1 if measured else None for leg in ('strategy','control')}
    drawdowns={}
    for leg in ('strategy','control'):
        peak=budget; worst=0.0
        for mark in comparison_marks:
            value=mark[leg+'_equity']; peak=max(peak,value); worst=min(worst,value/peak-1)
        drawdowns[leg]=worst if measured else None
    skew=abs((min(starts['strategy'])-min(starts['control'])).total_seconds()) if all(starts.values()) else None
    report={'trial_id':trial_id,'status':state['status'],'armed_at':state['armed_at'],'first_session':state['first_session'],
            'last_rebalance_session':state['last_rebalance_session'],'stop_reason':state['stop_reason'],
            'plan_hash':state['plan_hash'],'books':calculate_books(plan,orders),'orders':len(orders),
            'latest_mark_at':latest['observed_at'] if latest else None,'returns_after_modeled_costs':returns,
            'excess_return':returns['strategy']-returns['control'] if measured else None,
            'comparison_status':comparison_status,
            'first_fill_skew_seconds':skew,'economic_total_return_verified':False,
            'return_definition':'Paper price returns from broker fills and quote marks after modeled costs; dividends are not simulated or allocated.',
            'intraday_sampled_drawdown':drawdowns,'conclusion':'Prospective exploratory data only; no claim of an established edge.'}
    return {'report':report,'plan':plan,'orders':orders,'marks':marks,'comparison_marks':comparison_marks,
            'signal':dict(signal) if signal else None,
            'decision':dict(decision) if decision else None,'execution_control':dict(control) if control else None}


def request_trial_stop(database, trial_id: str, reason: str='requested_stop') -> bool:
    with database.connect() as c:
        result=c.execute("UPDATE paper_trials SET status='stopping',stop_reason=? WHERE trial_id=? AND status='armed'",(reason,trial_id))
        return bool(result.rowcount)
