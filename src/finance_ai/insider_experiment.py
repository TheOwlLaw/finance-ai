"""Declared SEC purchase-disclosure study; this module cannot create orders."""
from __future__ import annotations

from collections import Counter
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import time
from zoneinfo import ZoneInfo

from .providers.sec_insiders import SecInsiderArchive, parse_quarter
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

NY = ZoneInfo('America/New_York')
VERSION = 'sec-purchase-next-session-v1'


def daily_prices(bars: list[dict]) -> dict:
    result = {}
    for bar in bars:
        stamp = parse_timestamp(bar.get('t'))
        if stamp is None:
            raise ValueError('daily price lacks timestamp')
        day = stamp.astimezone(NY).date().isoformat()
        values = {key: float(bar[key]) for key in ('o','c')}
        if day in result or any(not math.isfinite(v) or v <= 0 for v in values.values()):
            raise ValueError('duplicate or invalid daily price')
        result[day] = values
    return result


def evaluate_disclosure(signal: dict, security_bars: list[dict], benchmark_bars: list[dict],
                        holding_sessions: int, cost_bps: float, as_of_exclusive: str) -> dict:
    if holding_sessions < 1 or not math.isfinite(cost_bps) or not 0 <= cost_bps < 10000:
        raise ValueError('invalid holding horizon or costs')
    benchmark = daily_prices(benchmark_bars)
    sessions = sorted(day for day in benchmark if day > signal['filing_date'] and day < as_of_exclusive)
    base = {key: signal[key] for key in ('accession','symbol','issuer_cik','filing_date','purchase_notional_usd')}
    if len(sessions) < holding_sessions:
        return {**base, 'status': 'not_mature', 'net_return': None, 'benchmark_return': None, 'excess_return': None}
    entry_day, exit_day = sessions[0], sessions[holding_sessions-1]
    benchmark_return = benchmark[exit_day]['c'] / benchmark[entry_day]['o'] - 1
    base.update(entry_session=entry_day, exit_session=exit_day, benchmark_return=benchmark_return)
    try:
        prices = daily_prices(security_bars)
    except (ValueError, KeyError, TypeError):
        return {**base,'status':'invalid_security_prices','net_return':None,'excess_return':None}
    if entry_day not in prices or exit_day not in prices:
        return {**base, 'status':'missing_security_prices','net_return':None,'excess_return':None}
    rate = cost_bps/10000
    # The benchmark is a passive gross matched-window control. Only the
    # strategy pays the modeled entry and exit costs, conservatively.
    net_return = prices[exit_day]['c']*(1-rate)/(prices[entry_day]['o']*(1+rate))-1
    return {**base, 'status':'evaluated','entry_price':prices[entry_day]['o'],
            'exit_price':prices[exit_day]['c'],'net_return':net_return,
            'excess_return':net_return-benchmark_return}


def summarize(outcomes: list[dict], policy: dict) -> dict:
    counts = dict(Counter(row['status'] for row in outcomes))
    mature = [row for row in outcomes if row['status'] != 'not_mature']
    measured = [row for row in mature if row['status'] == 'evaluated']
    count = len(measured)
    coverage = count/len(mature) if mature else 0
    worst_case = [row['excess_return'] if row['status']=='evaluated' else
                  policy['missing_prices_return_assumption']-row['benchmark_return'] for row in mature]
    mean_excess = sum(row['excess_return'] for row in measured)/count if count else None
    worst_mean = sum(worst_case)/len(worst_case) if worst_case else None
    reasons = []
    if count < policy['minimum_evaluated_events_each_period']:
        reasons.append('insufficient measured events')
    if coverage < policy['minimum_price_coverage']:
        reasons.append('insufficient price coverage')
    if mean_excess is None or mean_excess <= 0:
        reasons.append('mean net excess return not positive')
    if worst_mean is None or worst_mean <= 0:
        reasons.append('excess return not positive with missing prices treated as a full loss')
    return {'coverage':counts,'mature_events':len(mature),'evaluated_events':count,'price_coverage':coverage,
            'mean_net_return':sum(row['net_return'] for row in measured)/count if count else None,
            'mean_net_excess_return':mean_excess,'worst_case_mean_excess_return':worst_mean,
            'excess_win_rate':sum(row['excess_return']>0 for row in measured)/count if count else None,
            'unique_issuers':len({row['issuer_cik'] for row in measured}),
            'rejection_reasons':reasons,'passed_event_study_gate':not reasons}


def validate_policy(plan: dict) -> None:
    if (plan['required_document_type'] != '4' or not plan['require_direct_ownership']
            or not plan['require_officer_or_director'] or not plan['exclude_reported_10b5_1']
            or not plan['exclude_unknown_10b5_1'] or plan['market_feed'] != 'sip'):
        raise ValueError('unsupported insider policy')
    if plan['holding_sessions'] < 1 or plan['sample_hash_modulus'] < 1 or not 0 <= plan['sample_hash_remainder'] < plan['sample_hash_modulus']:
        raise ValueError('invalid horizon or sampling policy')
    if plan['minimum_disclosed_purchase_usd'] <= 0 or plan['minimum_filing_price_usd'] <= 0 or plan['maximum_disclosure_delay_days'] < 0:
        raise ValueError('invalid purchase thresholds')
    a,b=plan['validation_filing_dates']; c,d=plan['historical_holdout_filing_dates']
    if not a<=b<c<=d<plan['market_data_end_exclusive']:
        raise ValueError('filing periods must be ordered, disjoint, and precede price cutoff')
    for day in (a,b,c,d,plan['market_data_end_exclusive']):
        date.fromisoformat(day)
    if not 0 <= plan['one_way_cost_bps'] <= plan['stress_one_way_cost_bps'] < 10000:
        raise ValueError('invalid base or stress costs')
    policy=plan['eligibility']
    if policy['missing_prices_return_assumption'] != -1 or not policy['require_positive_mean_excess_each_period_at_base_and_stress_cost']:
        raise ValueError('unsupported missing-data or eligibility policy')


def run_study(plan: dict, signals: list[dict], prices: dict) -> dict:
    validate_policy(plan)
    benchmark=prices[plan['benchmark']]
    benchmark_days=sorted(daily_prices(benchmark))
    if not benchmark_days or benchmark_days[0] > plan['validation_filing_dates'][0]:
        raise ValueError('benchmark does not cover the declared start')
    if (date.fromisoformat(plan['market_data_end_exclusive'])-date.fromisoformat(benchmark_days[-1])).days>7:
        raise ValueError('benchmark does not cover the declared end')
    periods={}
    for name,key in (('validation','validation_filing_dates'),('historical_holdout','historical_holdout_filing_dates')):
        start,end=plan[key]
        selected=[signal for signal in signals if start<=signal['filing_date']<=end]
        scenarios={}
        for scenario,cost in (('base',plan['one_way_cost_bps']),('stress',plan['stress_one_way_cost_bps'])):
            outcomes=[evaluate_disclosure(signal,prices.get(signal['symbol'],[]),benchmark,
                       plan['holding_sessions'],cost,plan['market_data_end_exclusive']) for signal in selected]
            scenarios[scenario]={'one_way_cost_bps':cost,'summary':summarize(outcomes,plan['eligibility']),
                                 'outcomes':outcomes}
        periods[name]=scenarios
    passed=all(value['summary']['passed_event_study_gate'] for scenarios in periods.values() for value in scenarios.values())
    return {'version':VERSION,'experiment_id':plan['experiment_id'],'plan_hash':digest(plan),
            'signals_hash':digest(signals),'prices_hash':digest(prices),'periods':periods,
            'decision':'event_study_passed_portfolio_and_prospective_tests_required' if passed else 'event_study_rejected',
            'orders_enabled':False,'limitations':plan['limitations']}


def render_report(result: dict) -> str:
    lines=['# SEC insider purchase event study','',f"Decision: **{result['decision']}**.",'',
           'No orders were created. These are matched-event averages, not portfolio returns.','',
           '| Filing period | Cost per side | Measured events | Price coverage | Mean net return | Mean excess vs SPY | Missing-price worst-case excess |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for name,scenarios in result['periods'].items():
        for value in scenarios.values():
            summary=value['summary']
            def pct(key):
                return f"{summary[key]:.2%}" if summary[key] is not None else 'unavailable'
            lines.append(f"| {name} | {value['one_way_cost_bps']} bps | {summary['evaluated_events']} | "
                         f"{summary['price_coverage']:.1%} | {pct('mean_net_return')} | {pct('mean_net_excess_return')} | "
                         f"{pct('worst_case_mean_excess_return')} |")
    lines+=['','## Gate results','']
    for name,scenarios in result['periods'].items():
        for scenario,value in scenarios.items():
            lines.append(f"- {name}/{scenario}: {', '.join(value['summary']['rejection_reasons']) or 'passed event-study gate'}.")
    lines+=['','## Limits','']+['- '+item for item in result['limitations']]
    lines+=['',f"Plan hash: `{result['plan_hash']}`.",f"Signals hash: `{result['signals_hash']}`.",
            f"Prices hash: `{result['prices_hash']}`.",'']
    return '\n'.join(lines)


def execute_study(plan_path: Path, directory: Path, archive: SecInsiderArchive, market_data, progress=print) -> dict:
    plan=json.loads(plan_path.read_text(encoding='utf-8'))
    validate_policy(plan)
    if market_data.feed != plan['market_feed']:
        raise ValueError('market data feed differs from declared plan')
    directory.mkdir(parents=True,exist_ok=True)
    declaration=directory/'declaration.json'
    if declaration.exists():
        prior=json.loads(declaration.read_text(encoding='utf-8'))
        if prior['plan_hash'] != digest(plan) or digest(prior['plan']) != digest(plan):
            raise ValueError('study directory belongs to another declared plan')
    else:
        declaration.write_text(json.dumps({'declared_at':utc_now().isoformat(),'plan_hash':digest(plan),'plan':plan},indent=2),encoding='utf-8')
    reports=[]
    for quarter in plan['quarters']:
        path=archive.fetch_quarter(quarter)
        reports.append(parse_quarter(path,plan))
        progress({'stage':'filings','quarter':quarter,'sampled_signals':len(reports[-1]['signals'])})
        time.sleep(.15)
    signals={}
    for report in reports:
        for signal in report['signals']:
            prior=signals.get(signal['accession'])
            if prior and {k:v for k,v in prior.items() if k!='source_archive_hash'} != {k:v for k,v in signal.items() if k!='source_archive_hash'}:
                raise ValueError('conflicting original accession across archives')
            signals[signal['accession']]=signal
    signals=sorted(signals.values(),key=lambda row:(row['filing_date'],row['accession']))
    (directory/'filings.json').write_text(json.dumps({'reports':reports,'signals_hash':digest(signals)},indent=2),encoding='utf-8')
    low=plan['validation_filing_dates'][0]
    high=plan['historical_holdout_filing_dates'][1]
    signals=[signal for signal in signals if low<=signal['filing_date']<=high]
    price_dir=directory/'prices'
    price_dir.mkdir(exist_ok=True)
    symbols=sorted({row['symbol'] for row in signals}|{plan['benchmark']})
    prices={}
    failures={}
    # Fetch a week before the filing window so holiday/weekend boundaries do not
    # masquerade as missing leading data. Dates are evidence, not fitted choices.
    start=f'{int(low[:4])-1}-12-20'
    end=plan['market_data_end_exclusive']
    for index,symbol in enumerate(symbols):
        path=price_dir/(symbol+'.json')
        if path.exists():
            cached=json.loads(path.read_text(encoding='utf-8'))
            if (cached['feed'],cached['start'],cached['end'],cached['symbol']) != (market_data.feed,start,end,symbol) or digest(cached['bars']) != cached['bars_hash']:
                raise ValueError('price cache policy or content mismatch')
        else:
            try:
                bars=market_data.daily_bars(symbol,start,end)
                error=None
            except Exception as exc:
                bars=[]
                error={'type':type(exc).__name__,'status':getattr(exc,'code',None)}
            cached={'symbol':symbol,'feed':market_data.feed,'start':start,'end':end,
                    'captured_at':utc_now().isoformat(),'bars':bars,'bars_hash':digest(bars),'error':error}
            path.write_text(json.dumps(cached,sort_keys=True,allow_nan=False),encoding='utf-8')
            time.sleep(.4)
        prices[symbol]=cached['bars']
        if cached.get('error'):
            failures[symbol]=cached['error']
        if index%10==0 or index+1==len(symbols):
            progress({'stage':'prices','completed':index+1,'total':len(symbols),'errors':len(failures)})
    result=run_study(plan,signals,prices)
    source=Path(__file__).read_bytes()
    source_hash=hashlib.sha256(source).hexdigest()
    parser_source=Path(__file__).with_name('providers')/'sec_insiders.py'
    parser_raw=parser_source.read_bytes()
    parser_hash=hashlib.sha256(parser_raw).hexdigest()
    result.update(completed_at=utc_now().isoformat(),source_hash=source_hash,parser_hash=parser_hash,
                  archive_hashes={r['archive']:r['archive_hash'] for r in reports},price_fetch_errors=failures)
    (directory/f'engine-{source_hash[:12]}.py').write_bytes(source)
    (directory/f'parser-{parser_hash[:12]}.py').write_bytes(parser_raw)
    raw=json.dumps(result,indent=2,allow_nan=False)
    (directory/'results.json').write_text(raw,encoding='utf-8')
    (directory/f'result-{digest(result)[:16]}.json').write_text(raw,encoding='utf-8')
    (directory/'report.md').write_text(render_report(result),encoding='utf-8')
    return {'decision':result['decision'],'signals':len(signals),'symbols':len(symbols),
            'periods':{name:{scenario:value['summary'] for scenario,value in scenarios.items()}
                       for name,scenarios in result['periods'].items()}}
