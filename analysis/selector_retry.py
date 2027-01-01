"""Retry all symbols together on the next minute, only before the entry cutoff."""
from datetime import timedelta
from statistics import mean
from time import sleep
from analysis.selector_increment import ROOT, clients, load, store, stamp, boundary, MissingQuote
from analysis.selector_increment_results import report


def retry(market, session, names, plan, folder):
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    for minute in range(plan["entry_window_start_minutes_after_open"]+1,
                        plan["entry_window_end_minutes_after_open"]):
        when = stamp(session,"open")+timedelta(minutes=minute)
        key = dict(time=when.isoformat(),symbols=sorted(names),limits=limits)
        path = folder/(session["date"]+"-"+str(minute)+".json")
        if not path.exists():
            sleep(.6*len(names))
            try:
                result = dict(quotes=boundary(market,when,limits,sorted(names)))
            except MissingQuote as exc:
                result = dict(missing=str(exc))
            store(path,dict(key=key,**result))
        record = load(path)
        if record["key"] != key:
            raise ValueError("Quote request changed")
        if "quotes" in record:
            return minute,record["quotes"]
    return None,{}


if __name__=="__main__":
    market = clients()[1]
    sessions = {s["date"]:s for s in load(ROOT/"calendar.json")}
    folder = ROOT/"paired-retry"
    folder.mkdir(exist_ok=True)
    def recover(day,names,plan):
        minute,quotes = retry(market,sessions[day],names,plan,folder)
        print(day,sorted(names),minute,flush=True)
        return quotes
    rows = report(recover)
    for group in (rows,[r for r in rows if r[1]]):
        if group:
            print(len(group),mean(r[2] for r in group),mean(r[3] for r in group),
                  sum(r[2]>1e-9 for r in group),sum(r[3]>1e-9 for r in group),
                  sum(r[2]-r[3]>1e-9 for r in group))
