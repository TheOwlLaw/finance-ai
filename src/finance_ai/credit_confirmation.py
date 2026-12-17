"""Does credit confirmation improve a simple equity decline rule? Research only."""
from pathlib import Path
from statistics import median
from .rotation_replay import read, panel, liquidated
from .strategy_experiment import simulate, choose_target


def signals(history):
    if min(len(history[s]) for s in ('SPY','HYG','LQD')) < 22:
        raise ValueError('Missing monthly history')
    def change(s):
        return history[s][-1]/history[s][-22]
    return change('SPY')-1, change('HYG')/change('LQD')-1


def selector(mode):
    if mode not in ('both','equity','credit'):
        raise ValueError('Unknown signal')
    def select(history, plan):
        equity,credit = signals(history)
        active = {'both':equity<0 and credit<0,'equity':equity<0,'credit':credit<0}
        return choose_target(history,plan) if active[mode] else 'SPY'
    return select


def evaluate(days,bars,plan,start,end,bps):
    starts = [d for d in days if start<=d<=end][:21]
    if len(starts)!=21:
        raise ValueError('Need 21 schedules')
    rows = []
    for first in starts:
        row = {}
        for key in ('both','equity','credit'):
            run = simulate(days,bars,plan,first,end,'SPY',100,bps,selector=selector(key))
            row[key] = liquidated(run['equity_curve'],run['final_holding'] is not None,bps)
        row['spy'] = liquidated(run['benchmark_curve'],True,bps)
        rows.append(row)
    metrics = {k:tuple(round(100*median(r[k][m] for r in rows),2) for m in ('net','drawdown'))
               for k in rows[0]}
    wins = {k:sum(r['both']['net']>r[k]['net'] for r in rows) for k in ('spy','equity','credit')}
    passed = (min(wins['spy'],wins['equity'])>=14 and
              median(r['both']['drawdown'] for r in rows)>=median(r['spy']['drawdown'] for r in rows))
    return metrics,wins,passed


def dbc_episodes(days,bars,plan):
    """First qualifying close, then skip overlapping forward windows."""
    start = plan['lookback']
    horizon = plan['rebalance_sessions']
    select = selector('both')
    episodes = []
    for i in range(start,len(days)-horizon):
        if days[i]<'2017-01-01' or i<start:
            continue
        history = {s:[series[d]['c'] for d in days[i-plan['lookback']:i+1]]
                   for s,series in bars.items()}
        if select(history,plan) != 'DBC':
            continue
        entry,exit_day = days[i+1],days[i+horizon]
        def growth(s):
            return bars[s][exit_day]['c']/bars[s][entry]['o']
        episodes.append((days[i],entry,exit_day,growth('DBC'),growth('SPY')))
        start = i+horizon
    return episodes


def main():
    plan = read('config/paper_trial_v1.json')['strategy']
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    days,bars,_ = panel(directory,plan['symbols']+['HYG','LQD'])
    for row in dbc_episodes(days,bars,plan):
        print('DBC',*row,flush=True)
    for cost in (10,30):
        for start,end in [('2017-01-01',days[-1]),('2017-01-01','2022-12-31'),('2023-01-01',days[-1])]:
            print(cost,start,end,*evaluate(days,bars,plan,start,end,cost),flush=True)


if __name__ == '__main__':
    main()
