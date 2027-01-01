"""Compare the momentum paper rule to the selector on the same archived quotes."""
from datetime import timedelta
from time import sleep
from analysis.selector_quotes import (ROOT, trials, needs, calls, load, store, clients,
    stamp, boundary, MissingQuote, NY, parse_timestamp)
from analysis.selector_quote_results import adjusted, value

EXTRA = ROOT/"momentum"


def setup():
    plan,bars,paths = trials()
    picks = dict(calls(sorted(bars["SPY"]),bars,plan["strategy"]))
    momentum = [(days,{d:(picks[d][0],False) for d in schedule}) for days,schedule in paths]
    return plan,bars,paths,momentum


def collect():
    plan,_,paths,momentum = setup()
    market = clients()[1]
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    EXTRA.mkdir(exist_ok=True)
    original = needs(paths)
    wanted = needs(momentum)
    sessions = {r["date"]:r for r in load(ROOT/"calendar.json")}
    ends = {days[-1] for days,_ in paths}
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    for symbol in sorted(set.union(*wanted.values())):
        if not (ROOT/(symbol+".json")).exists() and not (EXTRA/(symbol+".json")).exists():
            raw = market._bars(symbol,min(wanted),max(wanted)+"T23:59:59Z","1Day","raw")
            store(EXTRA/(symbol+".json"),{parse_timestamp(r["t"]).astimezone(NY).date().isoformat():r for r in raw})
    for day,names in sorted(wanted.items()):
        missing = names-original.get(day,set())
        if not missing:
            continue
        session = sessions[day]
        when = (stamp(session,"close")-timedelta(seconds=5) if day in ends else
                stamp(session,"open")+timedelta(minutes=5))
        path = EXTRA/(day+".json")
        if not path.exists():
            sleep(.6*len(missing))
            try:
                record = dict(quotes=boundary(market,when,limits,sorted(missing)))
            except MissingQuote as exc:
                record = dict(missing=str(exc))
            store(path,dict(time=when.isoformat(),**record))


if __name__=="__main__":
    collect()
