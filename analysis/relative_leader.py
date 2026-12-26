"""Research only. Require both long and short relative leadership to leave SPY."""
from statistics import median

from analysis.leader_lag import early, recent, simulate
from finance_ai.expiring_momentum import read
from finance_ai.strategy_experiment import choose_target


def select(history, strategy):
    leader = choose_target(history, strategy)
    if leader in (None, "SPY"):
        return leader, "SPY"
    def growth(symbol):
        series = history[symbol]
        return series[-1]/series[-strategy["rebalance_sessions"]-1]
    n = strategy["lookback"]
    def long_growth(symbol):
        return history[symbol][-1]/history[symbol][-n-1]
    confirmed = long_growth(leader) > long_growth("SPY") and growth(leader) > growth("SPY")
    return leader, leader if confirmed else "SPY"


def schedule(days, bars, strategy):
    n = strategy["lookback"]
    if not 0 < strategy["rebalance_sessions"] <= n:
        raise ValueError("Invalid horizon")
    for i in range(n+1, len(days)):
        history = {s: [bars[s][d]["c"] for d in days[i-n-1:i]] for s in strategy["symbols"]}
        yield days[i], select(history, strategy)


def replay(grid, bars, picks, step, fee):
    for offset in range(step):
        sample = grid[offset:offset+step*((len(grid)-offset)//step)]
        if not sample:
            raise ValueError("Insufficient history for every start")
        def run(index):
            entries = {d:(picks[d][index],False) for d in sample[::step]}
            return simulate(sample,bars,entries,fee)
        base, alt = run(0), run(1)
        def annual(book):
            return (1+book["net"])**(252/len(sample))-1
        book = alt["base"]
        yield dict(annual=annual(book), vs_spy=annual(book)-annual(alt["spy"]),
                   vs_rotation=annual(book)-annual(base["base"]),
                   drawdown_gap=book["drawdown"]-alt["spy"]["drawdown"],
                   fills=book["trades"])


def summary(rows):
    return {**{key:round(100*median(r[key] for r in rows),2)
               for key in ("annual","vs_spy","vs_rotation","drawdown_gap")},
            "wins":sum(r["vs_spy"]>1e-10 for r in rows),
            "median_fills":median(r["fills"] for r in rows)}


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        picks = dict(schedule(days,bars,strategy))
        for start,end in [("2007","2012"),("2012","2017"),("2017","2022"),("2022","2027")]:
            grid = [d for d in picks if start <= d < end]
            if not grid:
                continue
            for fee in (10,30):
                rows = list(replay(grid,bars,picks,strategy["rebalance_sessions"],fee))
                print(grid[0],grid[-1],fee,summary(rows),flush=True)

    step = strategy["rebalance_sessions"]
    for year in range(2022,2027):
        grid = [d for d in picks if d.startswith(str(year))]
        print(year, summary(list(replay(grid,bars,picks,step,10))))
    grid = [d for d in picks if d >= "2022"]
    for symbol in strategy["symbols"]:
        if symbol == "SPY":
            continue
        removed = {d:(a,"SPY" if b==symbol else b) for d,(a,b) in picks.items()}
        print("Replace",symbol,"with SPY",summary(list(replay(grid,bars,removed,step,10))))
    stripped = {d:(a,"SPY" if b in ("GLD","DBC") else b) for d,(a,b) in picks.items()}
    print("Replace GLD and DBC",summary(list(replay(grid,bars,stripped,step,10))))
