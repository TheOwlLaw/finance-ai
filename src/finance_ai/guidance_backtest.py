"""Declared guidance-event endpoints and a SPY-funded long-only research book."""
from __future__ import annotations

from collections import Counter
import math

from .backtest import performance_metrics


def prepare_signals(documents: list[dict], plan: dict, sessions: list[str], incomplete_accessions=()) -> dict:
    counts, signals, cooldown = Counter(), [], {}
    indices = {day:index for index,day in enumerate(sessions)}
    incomplete = set(incomplete_accessions)
    universe = {(str(row['cik']).zfill(10),row['symbol']) for row in plan['issuers']}
    for row in sorted(documents,key=lambda value:(value['filed_on'],value['accession'])):
        if (str(row['cik']).zfill(10),row['symbol']) not in universe:
            counts['outside_declared_universe'] += 1; continue
        if not plan['filing_dates'][0] <= row['filed_on'] <= plan['filing_dates'][1]:
            counts['outside_filing_window'] += 1; continue
        if row['form'] != plan['required_form'] or plan['required_item'] not in row['items']:
            counts['not_original_earnings_filing'] += 1; continue
        if row['accession'] in incomplete:
            counts['incomplete_filing_evidence'] += 1; continue
        if not row['exhibits']:
            counts['no_captured_supporting_exhibit'] += 1; continue
        if any(exhibit['parser_version'] != plan['claim_parser_version'] for exhibit in row['exhibits']):
            raise ValueError('captured features differ from the declared parser version')
        wording = row['guidance_summary']['captured_wording']
        if wording != plan['required_captured_wording']:
            counts['wording_'+wording] += 1; continue
        later = [day for day in sessions if day > row['filed_on']]
        delay = plan['entry_full_sessions_after_filing_date']
        if len(later) < delay+plan['primary_holding_sessions']:
            counts['primary_horizon_not_mature'] += 1; continue
        entry = later[delay]
        if indices[entry] < cooldown.get(row['symbol'],-1):
            counts['issuer_cooldown'] += 1; continue
        cooldown[row['symbol']] = indices[entry]+plan['issuer_cooldown_sessions']
        period = next((name for name,(low,high) in plan['periods'].items() if low <= row['filed_on'] <= high),None)
        if period is None:
            raise ValueError('filing date is not assigned to a declared period')
        signals.append({'accession':row['accession'],'symbol':row['symbol'],'cik':row['cik'],
                        'filing_date':row['filed_on'],'period':period,'entry_session':entry,
                        'primary_exit_session':later[delay+plan['primary_holding_sessions']-1],
                        'secondary_exit_session':later[delay+plan['secondary_holding_sessions']-1]
                          if len(later) >= delay+plan['secondary_holding_sessions'] else None,
                        'document_url':row['document_url'],'parent_content_hash':row['content_hash'],
                        'exhibit_hashes':sorted(exhibit['content_hash'] for exhibit in row['exhibits']),
                        'wording_summary':row['guidance_summary']})
        counts['selected'] += 1
    return {'signals':signals,'selection_counts':dict(counts)}


def event_outcome(signal: dict, prices: dict, benchmark: dict, cost_bps: float, secondary=False) -> dict:
    exit_day = signal['secondary_exit_session' if secondary else 'primary_exit_session']
    base = {key:signal[key] for key in ('accession','symbol','period','entry_session')}
    base.update(exit_session=exit_day,one_way_cost_bps=cost_bps)
    if exit_day is None:
        return {**base,'status':'not_mature','excess_return':None,'net_return':None,'benchmark_return':None}
    entry_day = signal['entry_session']
    benchmark_return = benchmark[exit_day]['c']/benchmark[entry_day]['o']-1
    base['benchmark_return'] = benchmark_return
    if entry_day not in prices or exit_day not in prices:
        return {**base,'status':'missing_security_prices','excess_return':None,'net_return':None}
    rate = cost_bps/10000
    if not math.isfinite(rate) or not 0 <= rate < 1:
        raise ValueError('invalid event-study transaction costs')
    net_return = prices[exit_day]['c']*(1-rate)/(prices[entry_day]['o']*(1+rate))-1
    return {**base,'status':'evaluated','net_return':net_return,'excess_return':net_return-benchmark_return}


def summarize_events(outcomes: list[dict], missing_return=-1) -> dict:
    mature = [row for row in outcomes if row['status']!='not_mature']
    measured = [row for row in mature if row['status']=='evaluated']
    return {'status_counts':dict(Counter(row['status'] for row in outcomes)),
            'mature_events':len(mature),'evaluated_events':len(measured),
            'price_coverage':len(measured)/len(mature) if mature else 0,
            'mean_net_excess_return':sum(row['excess_return'] for row in measured)/len(measured) if measured else None,
            'missing_price_penalized_mean_excess':sum(row['excess_return'] if row['status']=='evaluated' else
                missing_return-row['benchmark_return'] for row in mature)/len(mature) if mature else None}


def simulate_guidance_tilt(signals: list[dict], prices: dict, sessions: list[str], plan: dict, cost_bps: float,
                           *, entry_reason: str = 'guidance_event') -> dict:
    benchmark = plan['benchmark']; config = plan['portfolio']; rate = cost_bps/10000
    if not math.isfinite(rate) or not 0 <= rate < 1:
        raise ValueError('invalid portfolio transaction costs')
    days = [day for day in sessions if plan['filing_dates'][0] <= day < plan['market_data_end_exclusive']]
    if not days:
        raise ValueError('no portfolio evaluation sessions')
    spy = prices[benchmark]; initial = config['initial_cash']
    spy_qty = initial/(spy[days[0]]['o']*(1+rate))
    benchmark_qty = initial/spy[days[0]]['o']
    curve = [{'observed_at':days[0]+' pre-open','equity':initial}]
    benchmark_curve = [{'observed_at':days[0]+' pre-open','equity':initial}]
    fills = [{'session':days[0],'symbol':benchmark,'side':'buy','quantity':spy_qty,'price':spy[days[0]]['o'],'reason':'initial_core'}]
    holdings, annual, skipped = {}, {}, []
    by_entry = {}
    for signal in signals:
        by_entry.setdefault(signal['entry_session'],[]).append(signal)
    for day in days:
        previous_equity = curve[-1]['equity']
        for signal in sorted(by_entry.get(day,[]),key=lambda row:row['accession']):
            symbol = signal['symbol']; stock = prices.get(symbol,{})
            reason = None
            if symbol in holdings or len(holdings) >= config['max_concurrent_events']:
                reason = 'concurrent_or_duplicate_position'
            elif day not in stock:
                reason = 'missing_entry_price'
            funding = previous_equity*config['event_allocation']
            if funding > spy_qty*spy[day]['o']+1e-7:
                reason = 'insufficient_core_funding'
            if reason:
                skipped.append({'accession':signal['accession'],'reason':reason}); continue
            sold = funding/spy[day]['o']; spy_qty -= sold
            stock_notional = funding*(1-rate)/(1+rate)
            quantity = stock_notional/stock[day]['o']
            holdings[symbol] = {'quantity':quantity,'exit':signal['primary_exit_session']}
            fills.extend([
                {'session':day,'symbol':benchmark,'side':'sell','quantity':sold,'price':spy[day]['o'],'reason':'fund_event'},
                {'session':day,'symbol':symbol,'side':'buy','quantity':quantity,'price':stock[day]['o'],'reason':entry_reason},
            ])
        for symbol, holding in list(holdings.items()):
            if day not in prices[symbol]:
                raise ValueError(f'missing held-position close: {symbol} {day}')
            if holding['exit'] == day:
                gross = holding['quantity']*prices[symbol][day]['c']
                bought = gross*(1-rate)/(spy[day]['c']*(1+rate)); spy_qty += bought
                fills.extend([
                    {'session':day,'symbol':symbol,'side':'sell','quantity':holding['quantity'],'price':prices[symbol][day]['c'],'reason':'time_exit'},
                    {'session':day,'symbol':benchmark,'side':'buy','quantity':bought,'price':spy[day]['c'],'reason':'restore_core'},
                ])
                del holdings[symbol]
        value = spy_qty*spy[day]['c']+sum(holding['quantity']*prices[symbol][day]['c'] for symbol,holding in holdings.items())
        passive = benchmark_qty*spy[day]['c']
        year = day[:4]
        if year not in annual:
            annual[year] = {'account_start':previous_equity,'benchmark_start':benchmark_curve[-1]['equity']}
        annual[year].update(account_end=value,benchmark_end=passive)
        curve.append({'observed_at':day,'equity':value,'active_positions':len(holdings)})
        benchmark_curve.append({'observed_at':day,'equity':passive})
    # Charge final liquidation without charging the gross passive comparator.
    curve[-1]['equity'] *= 1-rate
    annual[days[-1][:4]]['account_end'] = curve[-1]['equity']
    fills.append({'session':days[-1],'symbol':benchmark,'side':'sell','quantity':spy_qty,'price':spy[days[-1]]['c'],'reason':'final_liquidation'})
    if holdings:
        raise ValueError('declared evaluation window ended before a primary exit')
    yearly = {year:{'account_return':row['account_end']/row['account_start']-1,
                    'benchmark_return':row['benchmark_end']/row['benchmark_start']-1,
                    'excess_return':row['account_end']/row['account_start']-row['benchmark_end']/row['benchmark_start']}
              for year,row in annual.items()}
    metrics, passive_metrics = performance_metrics(curve,fills), performance_metrics(benchmark_curve)
    return {'one_way_cost_bps':cost_bps,'start':days[0],'end':days[-1],
            'performance':metrics,'benchmark_performance':passive_metrics,
            'excess_return':metrics['total_return']-passive_metrics['total_return'],
            'yearly':yearly,'equity_curve':curve,'benchmark_curve':benchmark_curve,
            'fills':fills,'skipped_entries':skipped}
