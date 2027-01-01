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


def fill_comparison(order, quote):
    if not order['filled_qty'] or not order['filled_avg_price']:
        return None
    sign = 1 if order['side']=='buy' else -1
    touch = quote['ask'] if sign==1 else quote['bid']
    mid = (quote['bid']+quote['ask'])/2
    fill = order['filled_avg_price']
    age = (parse_timestamp(quote['claimed_at'])-parse_timestamp(quote['quoted_at'])).total_seconds()
    return dict(feed=quote['feed'], age=age, bid=quote['bid'], ask=quote['ask'],
                mid_bps=sign*(fill/mid-1)*10000, touch_bps=sign*(fill/touch-1)*10000)


def execution_costs(orders, books):
    """Compare the same cumulative filled quantities with pre-order midpoints."""
    result = {}
    for leg, book in books.items():
        filled = [o for o in orders if o['leg']==leg and o['filled_qty']>0]
        covered = [o for o in filled if o.get('fill_comparison')]
        gap = reference = 0.0
        for order in covered:
            q = order['fill_comparison']
            mid = (q['bid']+q['ask'])/2
            qty = order['filled_qty']
            reference += qty*mid
            sign = 1 if order['side']=='buy' else -1
            gap += sign*qty*(order['filled_avg_price']-mid)
        complete = bool(reference) and len(covered)==len(filled)
        result[leg] = dict(filled=len(filled), covered=len(covered),
                           midpoint_gap=gap if complete else None,
                           weighted_bps=10000*gap/reference if complete else None,
                           modeled_cost=book['modeled_cost'])
    return result


def gap_attribution(net, budget, costs):
    """Return additive contributions at fixed fill quantities, in return units."""
    if net is None:
        return None
    strategy, control = costs["strategy"], costs["control"]
    if any(r["filled"] and r["midpoint_gap"] is None for r in (strategy, control)):
        return None
    execution = ((control["midpoint_gap"] or 0) - (strategy["midpoint_gap"] or 0)) / budget
    charges = (control["modeled_cost"] - strategy["modeled_cost"]) / budget
    return dict(midpoint=net-execution-charges, execution=execution, charges=charges)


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
        blocks = []
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='paper_trial_blocks'").fetchone():
            blocks = [dict(r) for r in c.execute('''SELECT * FROM paper_trial_blocks
                WHERE trial_id=? ORDER BY last_seen DESC LIMIT 30''',(trial_id,))]
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='paper_trial_quotes'").fetchone():
            quotes = {r['client_order_id']:r for r in c.execute("""SELECT q.* FROM paper_trial_quotes q
                JOIN paper_trial_orders o USING(client_order_id) WHERE o.trial_id=?""",(trial_id,))}
            for order in orders:
                quote = quotes.get(order['client_order_id'])
                if quote:
                    order['fill_comparison'] = fill_comparison(order,quote)
        marks=[dict(r) for r in c.execute('SELECT observed_at,execution_session,strategy_equity,control_equity,id FROM paper_trial_marks WHERE trial_id=? ORDER BY observed_at,id',(trial_id,))]
        signal=c.execute('SELECT signal_session,target,manifest_hash FROM paper_trial_signals WHERE trial_id=? AND plan_hash=? ORDER BY signal_session DESC LIMIT 1',(trial_id,state['plan_hash'])).fetchone()
        decision=c.execute('SELECT execution_session,signal_session,target,status FROM paper_trial_decisions WHERE trial_id=? ORDER BY execution_session DESC LIMIT 1',(trial_id,)).fetchone()
        first_completed=c.execute(
            """SELECT execution_session,target,created_at FROM paper_trial_decisions
               WHERE trial_id=? AND status='completed' ORDER BY execution_session LIMIT 1""",
            (trial_id,),
        ).fetchone()
        # A mark taken immediately before submission can share a rounded fill timestamp.
        # Verify the actual books before using any mark as the first common baseline.
        current_books = calculate_books(plan, orders)
        # A later partial fill or corrected average can share a mark timestamp.
        latest_books = None
        if marks and first_completed:
            payload = c.execute("SELECT payload_json FROM paper_trial_marks WHERE id=? AND trial_id=?",
                                (marks[-1]['id'], trial_id)).fetchone()
            if payload:
                latest_books = json.loads(payload['payload_json'])['books']
        baseline_id = None
        if first_completed:
            # A positive position alone can still represent a partial or superseded fill.
            # Later rebalances must not change the opening comparison.
            opening_books = calculate_books(plan, [
                order for order in orders
                if order['execution_session'] <= first_completed['execution_session']
            ])
            for mark in c.execute("""SELECT id,payload_json FROM paper_trial_marks
                    WHERE trial_id=? AND execution_session>=? ORDER BY observed_at,id""",
                    (trial_id, first_completed['execution_session'])):
                books = json.loads(mark['payload_json'])['books']
                if books != opening_books:
                    continue
                positions = books['strategy']['positions']
                target = first_completed['target']
                matches = positions.get(target,0)>0 if target else not positions
                if matches and books['control']['positions'].get(plan['benchmark'],0)>0:
                    baseline_id = mark['id']
                    break
        control=c.execute('SELECT frozen,reason,updated_at FROM execution_control WHERE id=1').fetchone()
    budget=plan['initial_cash_each_leg']
    latest=marks[-1] if marks else None
    fills = [(order, parse_timestamp(order['filled_at'])) for order in orders if order['filled_qty'] > 0]
    skew = None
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
            if len(leg_starts) == 2:
                skew = abs((leg_starts[0]-leg_starts[1]).total_seconds())
            comparison_start = max(*leg_starts, parse_timestamp(first_completed['created_at']))
            comparison_marks = [
                mark for mark in marks if baseline_id is not None and mark['id'] >= baseline_id
                and mark['execution_session'] >= first_completed['execution_session']
                and parse_timestamp(mark['observed_at']) >= comparison_start
            ]
            valued = latest is not None and latest_books == current_books and all(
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
    entry = None
    if measured:
        first = comparison_marks[0]
        subsequent = None
        if (parse_timestamp(latest['observed_at']) > parse_timestamp(first['observed_at'])
                and min(first['strategy_equity'],first['control_equity']) > 0):
            subsequent = (latest['strategy_equity']/first['strategy_equity']
                          - latest['control_equity']/first['control_equity'])
        # Both contributions use the original budget, unlike rebased returns.
        later_gap = None
        if parse_timestamp(latest['observed_at']) > parse_timestamp(first['observed_at']):
            later_gap = ((latest['strategy_equity']-first['strategy_equity'])
                         -(latest['control_equity']-first['control_equity']))/budget
        entry = dict(observed_at=first['observed_at'],
                     later_gap=later_gap,
                     initial_gap=(first['strategy_equity']-first['control_equity'])/budget,
                     subsequent_excess=subsequent)
    for mark in marks:
        mark.pop('id')
    report={'trial_id':trial_id,'status':state['status'],'armed_at':state['armed_at'],'first_session':state['first_session'],
            'last_rebalance_session':state['last_rebalance_session'],'stop_reason':state['stop_reason'],
            'plan_hash':state['plan_hash'],'books':current_books,'orders':len(orders),
            'latest_mark_at':latest['observed_at'] if latest else None,'returns_after_modeled_costs':returns,
            'excess_return':returns['strategy']-returns['control'] if measured else None,
            'comparison_status':comparison_status,
            'first_fill_skew_seconds':skew,'entry_comparison':entry,'economic_total_return_verified':False,
            'return_definition':'Paper price returns from broker fills and quote marks after modeled costs; dividends are not simulated or allocated.',
            'intraday_sampled_drawdown':drawdowns,'conclusion':'Prospective exploratory data only; no claim of an established edge.'}
    return {'report':report,'blocks':blocks,'plan':plan,'orders':orders,'marks':marks,'comparison_marks':comparison_marks,
            'signal':dict(signal) if signal else None,
            'decision':dict(decision) if decision else None,'execution_control':dict(control) if control else None}


def request_trial_stop(database, trial_id: str, reason: str='requested_stop') -> bool:
    with database.connect() as c:
        result=c.execute("UPDATE paper_trials SET status='stopping',stop_reason=? WHERE trial_id=? AND status='armed'",(reason,trial_id))
        return bool(result.rowcount)


def unmatched_entry(snapshot):
    """Show recorded exposure without inferring a pending broker order's outcome."""
    report = snapshot["report"]
    if report["comparison_status"]!="awaiting_matched_entry" or report["last_rebalance_session"]:
        return None
    books = report["books"]
    exposed = [leg for leg in ("strategy","control") if books[leg]["positions"]]
    if len(exposed)!=1:
        return None
    leg, = exposed
    other = "control" if leg=="strategy" else "strategy"
    decision = snapshot.get("decision")
    if other=="strategy" and decision and decision["target"] is None:
        return None
    orders = [o for o in snapshot["orders"] if o["leg"]==other and o["side"]=="buy"]
    return dict(leg=leg,other=other,positions=books[leg]["positions"],
                cash=books[leg]["cash"],order_status=orders[-1]["status"] if orders else None)
