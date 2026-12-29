"""Delayed historical SIP quotes for disjoint selector trials. No orders."""
from datetime import timedelta
from time import sleep
from pathlib import Path
from analysis.selector_entry import starts, required, clients, panel, calls, votes, orders, read
from finance_ai.afternoon_breadth import load, store
from finance_ai.inventory_quotes import boundary, MissingQuote
from finance_ai.strategy_experiment import NY
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp

ROOT = Path("research_runs/selector-quotes-v1")


def trials():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days,bars = panel(strategy["symbols"])
    picks = dict(calls(days,bars,strategy))
    grid = list(picks)
    fee = plan["cost_bps_each_fill"]
    daily = dict(votes(grid,bars,picks,21,fee))
    paths = [(grid[i:i+63],orders(grid,picks,daily,i,63,21)) for i in starts(len(grid))]
    return plan,bars,paths


def needs(paths):
    result = {}
    for days,schedule in paths:
        result.update(required(schedule,True))
        result[days[-1]] = {"SPY","QQQ",schedule[max(schedule)][0]} - {None,""}
    return result


def collect():
    plan,bars,paths = trials()
    ROOT.mkdir(parents=True,exist_ok=True)
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    needed = needs(paths)
    ends = {days[-1] for days,_ in paths}
    calendar = ROOT/"calendar.json"
    if not calendar.exists():
        store(calendar,broker.calendar(min(needed),max(needed)))
    sessions = {r["date"]:r for r in load(calendar)}
    for symbol in sorted(set.union(*needed.values())):
        path = ROOT/(symbol+".json")
        if not path.exists():
            raw = market._bars(symbol,min(needed),max(needed)+"T23:59:59Z","1Day","raw")
            store(path,{parse_timestamp(r["t"]).astimezone(NY).date().isoformat():r for r in raw})
    print(len(paths),len(needed),flush=True)
    for day,names in sorted(needed.items()):
        session = sessions[day]
        when = (stamp(session,"close")-timedelta(seconds=5) if day in ends else
                stamp(session,"open")+timedelta(minutes=5))
        key = dict(time=when.isoformat(),symbols=sorted(names),limits=limits)
        path = ROOT/(day+".json")
        if not path.exists():
            sleep(.55*len(names))
            try:
                record = dict(quotes=boundary(market,when,limits,sorted(names)))
            except MissingQuote as exc:
                record = dict(missing=str(exc))
            store(path,dict(key=key,**record))
        if load(path)["key"]!=key:
            raise ValueError("Unexpected quote request")


if __name__=="__main__":
    collect()
