"""Test the fixed 09:09 rule on the two remaining disjoint months per trial."""
from datetime import timedelta
from time import sleep
from analysis.selector_premarket import (ROOT, FOLDER, PAIR, LIMITS, trials, clients, stamp,
    boundary, MissingQuote, store, load, classify, adjusted, relative, summarize)

CACHE = ROOT/"premarket-replication"


def blocks(paths):
    previous = None
    for days,schedule in paths[1:]:
        if len(days)!=63 or sorted(set(days))!=days or previous and days[0]<=previous:
            raise ValueError("Invalid trial order")
        previous = days[-1]
        for i in (21,42):
            yield days[i-1],days[i],days[i+20],schedule[days[i]][0]


def quote(market, session, kind):
    day = session["date"]
    at = {"prior":stamp(session,"close")-timedelta(seconds=5),
          "pre":stamp(session,"open")-timedelta(minutes=21),
          "entry":stamp(session,"open")+timedelta(minutes=5)}[kind]
    path = CACHE/(day+"-"+kind+".json")
    if not path.exists():
        sleep(.6)
        try:
            data = dict(quotes=boundary(market,at,LIMITS,PAIR))
        except MissingQuote as exc:
            data = dict(missing=str(exc))
        store(path,dict(at=at.isoformat(),**data))
    record = load(path)
    if record["at"]!=at.isoformat():
        raise ValueError("Wrong quote time")
    return record.get("quotes")


def sample():
    plan,bars,paths = trials()
    market = clients()[1]
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    CACHE.mkdir(exist_ok=True)
    calendar = {s["date"]:s for s in load(ROOT/"calendar.json")}
    raw = {s:load(ROOT/(s+".json")) for s in PAIR}
    ends = {days[-1] for days,_ in paths}
    def close(day):
        if day in ends:
            return load(ROOT/(day+".json")).get("quotes")
        if (FOLDER/(day+".json")).exists():
            return load(FOLDER/(day+".json")).get("quotes")
        return quote(market,calendar[day],"prior")
    def scaled(q,d):
        return {s:adjusted(q[s],raw[s][d],bars[s][d]) for s in PAIR}
    for prior,day,end,holding in blocks(paths):
        base,pre = close(prior),quote(market,calendar[day],"pre")
        label = classify(base,pre) if base and pre else "missing"
        entry,last = quote(market,calendar[day],"entry"),close(end)
        outcome = relative(scaled(entry,day),scaled(last,end),plan["cost_bps_each_fill"]) if entry and last else None
        yield day,label,holding,outcome


if __name__=="__main__":
    rows = list(sample())
    summarize(rows)
    print("Selector chose QQQ")
    summarize([r for r in rows if r[2]=="QQQ"])
