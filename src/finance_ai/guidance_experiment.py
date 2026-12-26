"""Declared retrospective guidance screening. No broker orders are created."""
from __future__ import annotations

from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path

from .filing_exhibits import SUPPORTED_CLAIM_VERSIONS
from .filing_research import SecFilingResearch, read_filing_research
from .guidance_backtest import prepare_signals, event_outcome, summarize_events, simulate_guidance_tilt
from .insider_experiment import daily_prices
from .sec_filing_history import HistoricalFilingFetch
from .storage import Database
from .strategy_experiment import digest
from .timeutils import utc_now


VERSION = 'guidance-spy-funded-tilt-v1'


def save(path: Path, value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')


def validate_plan(plan):
    if (plan['required_form']!='8-K' or plan['required_item']!='2.02' or
        plan['required_captured_wording']!='raised' or plan['claim_parser_version'] not in SUPPORTED_CLAIM_VERSIONS or
        plan['benchmark']!='SPY' or plan['market_feed']!='sip' or plan['portfolio']['residual_asset']!='SPY'):
        raise ValueError('unsupported guidance experiment policy')
    low,high = map(date.fromisoformat,plan['filing_dates'])
    if not date.fromisoformat(plan['market_data_start']) < low <= high < date.fromisoformat(plan['market_data_end_exclusive']):
        raise ValueError('invalid filing and market-data date windows')
    for key in ('primary_holding_sessions','secondary_holding_sessions','issuer_cooldown_sessions'):
        if not isinstance(plan[key],int) or plan[key]<1:
            raise ValueError('invalid session policy')
    if not isinstance(plan['entry_full_sessions_after_filing_date'],int) or plan['entry_full_sessions_after_filing_date']<1:
        raise ValueError('an intervening full trading session is required')
    if plan['issuer_cooldown_sessions'] < plan['secondary_holding_sessions']:
        raise ValueError('issuer cooldown permits overlapping declared horizons')
    if not 0 <= plan['one_way_cost_bps'] <= plan['stress_one_way_cost_bps'] < 10000:
        raise ValueError('invalid costs')
    book = plan['portfolio']; gate = plan['eligibility']
    if not (math.isfinite(book['initial_cash']) and book['initial_cash']>0 and 0<book['event_allocation']<=1
            and isinstance(book['max_concurrent_events'],int) and book['max_concurrent_events']>=1
            and book['event_allocation']*book['max_concurrent_events']<=1):
        raise ValueError('portfolio must be bounded and unlevered')
    if gate['missing_event_return_assumption']!=-1 or not 0<gate['minimum_price_coverage']<=1:
        raise ValueError('unsupported missing-price policy')
    if any(not isinstance(gate[key],int) or gate[key]<1 for key in ('minimum_evaluated_primary_events_each_period','minimum_distinct_issuers')):
        raise ValueError('minimum evidence requirements must be positive integers')
    if not isinstance(plan['collection']['max_scans'],int) or not 1<=plan['collection']['max_scans']<=100:
        raise ValueError('invalid corpus collection scan limit')
    for key in ('require_complete_declared_filing_corpus','require_positive_primary_mean_excess_each_period_at_both_costs',
                'require_positive_portfolio_excess_each_period_at_both_costs','require_portfolio_drawdown_no_worse_than_spy',
                'prospective_validation_required'):
        if gate[key] is not True: raise ValueError('declared evaluation requirements cannot be disabled')
    previous = None
    for period_low,period_high in plan['periods'].values():
        a,b = map(date.fromisoformat,(period_low,period_high))
        if a>b or a<low or b>high or (previous and a<=previous):
            raise ValueError('evaluation periods are invalid or overlap')
        previous = b


def collect_corpus(plan, directory, user_agent, progress=print):
    limits = plan['collection']
    policy = {**limits,'issuers':plan['issuers'],'filing_dates':plan['filing_dates'],
              'required_form':plan['required_form'],'required_item':plan['required_item'],
              'claim_parser_version':plan['claim_parser_version'],
              'lookback_days':1,'poll_seconds':900}
    database = Database(directory/'corpus.sqlite3')
    fetch = HistoricalFilingFetch(directory/'sec_responses',plan['filing_dates'],limits['max_history_files_per_issuer'],
                                 request_interval=limits['min_request_interval_seconds'])
    collector = SecFilingResearch(database,directory/'filing_archive',policy,user_agent,fetch=fetch)
    path = directory/'collection-progress.json'
    prior = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'plan_hash':digest(plan),'reports':[]}
    if prior['plan_hash']!=digest(plan): raise ValueError('collection progress belongs to a different plan')
    reports = prior['reports']
    for index in range(limits['max_scans']):
        report = collector.collect(); reports.append(report)
        save(path,{'plan_hash':digest(plan),'reports':reports})
        save(directory/('collection-'+digest(report)[:16]+'.json'),report)
        progress({'stage':'corpus','iteration':index+1,**report})
        if report['status']=='ok' or report['captured']+report['exhibits_captured']==0:
            break
    documents = read_filing_research(database.path,limit=None)['documents']
    latest = reports[-1]
    complete = (latest['status']=='ok' and latest.get('unknown_item_rows',0)==0 and
                latest['issuers_ok']==len(plan['issuers']) and len(documents)==latest['discovered'])
    incomplete = {row['accession'] for row in latest['errors'] if row.get('accession')}
    return documents,latest,complete,incomplete


def cache_calendar(directory, plan, calendar_provider):
    start,end = plan['market_data_start'],plan['market_data_end_exclusive']
    path = directory/'calendar.json'
    if path.exists():
        record = json.loads(path.read_text())
        if (record['start'],record['end_exclusive'])!=(start,end) or digest(record['rows'])!=record['rows_hash']:
            raise ValueError('cached trading calendar differs from declared inputs')
    else:
        rows = calendar_provider(start,(date.fromisoformat(end)-timedelta(days=1)).isoformat())
        record = {'start':start,'end_exclusive':end,'rows':rows,'rows_hash':digest(rows),'retrieved_at':utc_now().isoformat()}
        save(path,record)
    days = [row['date'] for row in record['rows']]
    if not days or days!=sorted(set(days)) or any(not start<=day<end for day in days):
        raise ValueError('trading calendar is empty, duplicated, unsorted, or outside the requested window')
    for day in days: date.fromisoformat(day)
    return days


def cache_prices(directory, plan, market, progress):
    directory.mkdir(exist_ok=True)
    values,failures = {},{}
    for symbol in sorted({row['symbol'] for row in plan['issuers']}|{plan['benchmark']}):
        path = directory/(symbol+'.json')
        try:
            if path.exists():
                row=json.loads(path.read_text())
                if (row['symbol'],row['feed'],row['start'],row['end'])!=(symbol,market.feed,plan['market_data_start'],plan['market_data_end_exclusive']):
                    raise ValueError('cached price request differs from declaration')
                if row.get('adjustment')!='all': raise ValueError('cached prices are not declared adjusted bars')
                if digest(row['bars'])!=row['bars_hash']: raise ValueError('cached prices failed hash verification')
            else:
                bars=market.daily_bars(symbol,plan['market_data_start'],plan['market_data_end_exclusive'])
                row={'symbol':symbol,'feed':market.feed,'start':plan['market_data_start'],'end':plan['market_data_end_exclusive'],
                     'bars':bars,'bars_hash':digest(bars),'retrieved_at':utc_now().isoformat(),'adjustment':'all'}
                save(path,row)
            normalized=daily_prices(row['bars'])
            values[symbol]={day:bar for day,bar in normalized.items() if plan['market_data_start']<=day<plan['market_data_end_exclusive']}
            if not values[symbol]: raise ValueError('no usable historical prices')
        except Exception as exc:
            values[symbol]={}; failures[symbol]=f'{type(exc).__name__}: {exc}'
        progress({'stage':'prices','symbol':symbol,'sessions':len(values[symbol]),'error':failures.get(symbol)})
    return values,failures


def evaluate(plan, selection, prices, sessions, corpus_complete, corpus_report, price_failures):
    benchmark=prices.get(plan['benchmark'],{})
    if set(benchmark)!=set(sessions):
        raise ValueError('benchmark daily bars do not cover the independently fetched trading calendar exactly')
    scenarios={}; reasons=[]; gate=plan['eligibility']; signals=selection['signals']
    if not corpus_complete: reasons.append('declared filing/exhibit corpus is incomplete')
    if price_failures: reasons.append('one or more declared securities have price-data failures')
    if len({row['symbol'] for row in signals})<gate['minimum_distinct_issuers']:
        reasons.append('too few distinct issuers with selected guidance events')
    for cost in (plan['one_way_cost_bps'],plan['stress_one_way_cost_bps']):
        primary=[event_outcome(row,prices.get(row['symbol'],{}),benchmark,cost) for row in signals]
        secondary=[event_outcome(row,prices.get(row['symbol'],{}),benchmark,cost,True) for row in signals]
        periods={}
        for name in plan['periods']:
            summary=summarize_events([row for row in primary if row['period']==name],gate['missing_event_return_assumption'])
            periods[name]=summary
            if summary['evaluated_events']<gate['minimum_evaluated_primary_events_each_period']:
                reasons.append(f'{name} at {cost} bps: insufficient primary events')
            if summary['price_coverage']<gate['minimum_price_coverage']:
                reasons.append(f'{name} at {cost} bps: insufficient event price coverage')
            if summary['mean_net_excess_return'] is None or summary['mean_net_excess_return']<=1e-12:
                reasons.append(f'{name} at {cost} bps: primary mean excess is not positive')
            if summary['missing_price_penalized_mean_excess'] is None or summary['missing_price_penalized_mean_excess']<=1e-12:
                reasons.append(f'{name} at {cost} bps: missing-price-penalized excess is not positive')
        try:
            portfolio=simulate_guidance_tilt(signals,prices,sessions,plan,cost)
            for name in plan['periods']:
                if portfolio['yearly'].get(name,{}).get('excess_return',-1)<=1e-12:
                    reasons.append(f'{name} at {cost} bps: portfolio did not beat SPY')
            if portfolio['performance']['max_drawdown']<portfolio['benchmark_performance']['max_drawdown']-1e-12:
                reasons.append(f'{cost} bps: portfolio drawdown is worse than SPY')
        except (ValueError,KeyError) as exc:
            portfolio={'status':'coverage_failure','error':str(exc)}
            reasons.append(f'{cost} bps: portfolio valuation coverage failed')
        scenarios[str(cost)]={'primary_events':primary,'secondary_events':secondary,'periods':periods,
                              'secondary_summary':summarize_events(secondary),'portfolio':portfolio}
    return {'engine_version':VERSION,'experiment_id':plan['experiment_id'],'plan_hash':digest(plan),
            'selection':selection,'corpus_complete':corpus_complete,'latest_collection':corpus_report,
            'price_failures':price_failures,'scenarios':scenarios,'rejection_reasons':list(dict.fromkeys(reasons)),
            'decision':'rejected' if reasons else 'retrospective_screen_only_prospective_confirmation_required',
            'interpretation':'Exploratory historical screen; event means are not portfolio returns, and partial-source portfolio results are descriptive only.'}


def render_report(result):
    lines=['# Explicit guidance / SPY-funded tilt study','',f"Decision: **{result['decision']}**.",'',result['interpretation'],'',
           f"Selected filing events: {len(result['selection']['signals'])}. Complete declared corpus: {result['corpus_complete']}."]
    for cost,scenario in result['scenarios'].items():
        lines.extend(['',f'## {cost} bps per trade','',
                      '| Cost per side | Filing period | Priced events | Mean five-session excess (pp) |',
                      '|---|---|---:|---:|'])
        for period,summary in scenario['periods'].items():
            excess=summary['mean_net_excess_return']
            lines.append(f"| {cost} bps | {period} | {summary['evaluated_events']} | {excess*100:+.2f} |" if excess is not None else
                         f"| {cost} bps | {period} | 0 | unavailable |")
        portfolio=scenario['portfolio']
        if portfolio.get('status')=='coverage_failure':
            lines.extend(['',f"Portfolio at {cost} bps: coverage failure: {portfolio['error']}"])
        else:
            lines.extend(['',f"Portfolio at {cost} bps: {portfolio['performance']['total_return']:.2%}; gross SPY: {portfolio['benchmark_performance']['total_return']:.2%}; excess: {portfolio['excess_return']*100:+.2f} percentage points.",
                          f"Drawdown: {portfolio['performance']['max_drawdown']:.2%}; SPY: {portfolio['benchmark_performance']['max_drawdown']:.2%}. Evaluation: {portfolio['start']} through {portfolio['end']}."])
    lines.extend(['','## Original rejection reasons','']+['- '+reason for reason in result['rejection_reasons']])
    lines.extend(['','Secondary 20-session diagnostics cannot rescue the primary test. Current-issuer selection, uncertified document vintages, imperfect wording/subject extraction, source gaps, and adjusted-price simulation limit interpretation. No paper orders or trial settings were changed.'])
    return '\n'.join(lines)+'\n'


def execute_study(plan_path, directory, user_agent, market, calendar_provider, progress=print):
    plan=json.loads(Path(plan_path).read_text(encoding='utf-8')); validate_plan(plan)
    if market.feed!=plan['market_feed']: raise ValueError('market feed differs from declared plan')
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    declared=directory/'declaration.json'
    if declared.exists():
        prior=json.loads(declared.read_text(encoding='utf-8-sig'))
        if prior['plan_hash']!=digest(plan) or digest(prior['plan'])!=digest(plan):
            raise ValueError('study directory contains a different declaration')
    else:
        save(declared,{'declared_at':utc_now().isoformat(),'plan':plan,'plan_hash':digest(plan),'prices_fetched':False})
    sources={}
    for name in ('guidance_experiment.py','guidance_backtest.py','filing_research.py','filing_exhibits.py','sec_filing_history.py'):
        raw=Path(__file__).with_name(name).read_bytes(); sha=hashlib.sha256(raw).hexdigest(); sources[name]=sha
        (directory/(name.removesuffix('.py')+'-'+sha[:12]+'.py')).write_bytes(raw)
    documents,report,complete,incomplete=collect_corpus(plan,directory,user_agent,progress)
    days=cache_calendar(directory,plan,calendar_provider)
    selection=prepare_signals(documents,plan,days,incomplete)
    selection['selection_saved_at']=utc_now().isoformat()
    selection['prior_price_artifacts_present']=bool(list((directory/'prices').glob('*.json'))) if (directory/'prices').exists() else False
    selection['signals_hash']=digest(selection['signals'])
    signal_path=directory/('signals-'+selection['signals_hash'][:16]+'.json')
    if not signal_path.exists(): save(signal_path,selection)
    progress({'stage':'selection','counts':selection['selection_counts'],'signals':len(selection['signals']),
              'corpus_complete':complete,'prices_fetched_in_this_run':False})
    prices,failures=cache_prices(directory/'prices',plan,market,progress)
    try:
        result=evaluate(plan,selection,prices,days,complete,report,failures)
        result.update(completed_at=utc_now().isoformat(),source_hashes=sources,limitations=plan['limitations'])
        save(directory/'results.json',result); save(directory/('result-'+digest(result)[:16]+'.json'),result)
        (directory/'report.md').write_text(render_report(result),encoding='utf-8')
    except ValueError as exc:
        result={'decision':'coverage_failure','error':str(exc),'plan_hash':digest(plan),'source_hashes':sources,
                'completed_at':utc_now().isoformat(),'price_failures':failures,'selection':selection}
        save(directory/'coverage_failure.json',result)
    progress({'stage':'complete','decision':result['decision'],'report':str(directory/'report.md')})
    return result
