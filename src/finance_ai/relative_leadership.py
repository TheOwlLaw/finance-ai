"""Long-only relative leadership with buy-and-hold exposure controls."""
import json
from pathlib import Path
from statistics import median

from .rotation_replay import liquidated, panel, read
from .strategy_experiment import digest, simulate

CONTROLS = ('SPY', 'QQQ', 'equal', 'matched')


def leader(history, plan):
    first = -1-plan['lookback']
    spy, qqq = history['SPY'], history['QQQ']
    return 'QQQ' if qqq[-1]/qqq[first] > spy[-1]/spy[first] else 'SPY'


def passive(days, bars, weight, bps):
    shares = {s: 100*w/(bars[s][days[0]]['o']*(1+bps/10000))
              for s,w in [('SPY',1-weight),('QQQ',weight)]}
    curve = [dict(equity=100)]
    for d in days:
        curve.append(dict(equity=sum(shares[s]*bars[s][d]['c'] for s in shares)))
    return liquidated(curve, True, bps)


def replay(days, bars, plan, start, end):
    bps = plan['cost_bps']
    run = simulate(days,bars,plan,start,end,'SPY',100,bps,selector=leader)
    window = [d for d in days if start <= d <= end]
    decisions = {d['fill_session']:d['target'] for d in run['decisions']}
    held = None
    count = 0
    for day in window:
        held = decisions.get(day, held)
        count += held == 'QQQ'
    weight = count/len(window)
    row = dict(start=window[0],end=window[-1],qqq_share=weight, fills=len(run['fills'])+1,
               active=liquidated(run['equity_curve'],True,bps), decisions=digest(run['decisions']))
    for name, w in zip(CONTROLS, (0,1,.5,weight)):
        row[name] = passive(window,bars,w,bps)
    # Each fully invested holding incurs one purchase and sale, including liquidation.
    round_trip = (1-bps/10000)/(1+bps/10000)
    row['gross_gap_spy'] = ((1+row['active']['net'])/round_trip**(row['fills']//2)
                            - (1+row['SPY']['net'])/round_trip)
    return row


def screen(rows):
    if len(rows)!=21 or len({r['start'] for r in rows})!=21:
        raise ValueError('Expected 21 distinct starts')
    gaps = {}
    for key in CONTROLS:
        delta = [r['active']['net']-r[key]['net'] for r in rows]
        gaps[key] = dict(wins=sum(d>1e-10 for d in delta), median_gap=median(delta))
    dd = {k:median(r[k]['drawdown'] for r in rows) for k in ('active','equal','SPY','QQQ')}
    passed = dd['active'] >= dd['equal'] and all(gaps[k]['median_gap']>1e-10 for k in ('SPY','equal','matched'))
    return dict(passed=passed,drawdowns=dd,gaps=gaps,
                gross_wins_spy=sum(r['gross_gap_spy']>1e-10 for r in rows),
                gross_median_gap_spy=median(r['gross_gap_spy'] for r in rows),
                median_qqq_share=median(r['qqq_share'] for r in rows))


def main():
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    plan = read('config/relative_leadership_v1.json')
    days, bars, inputs = panel(directory,plan['symbols'])
    report = dict(plan=plan, inputs=inputs, periods={})
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        rows = [replay(days,bars,plan,d,end) for d in [d for d in days if start<=d<=end][:21]]
        result = screen(rows)
        report['periods'][start+'/'+end] = dict(rows=rows,result=result)
        print(start,end,result)
    path = directory/('leadership-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
