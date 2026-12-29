"""Check whether premarket QQQ leadership persists over the selector's first month."""
from datetime import timedelta
from time import sleep
from statistics import mean, median

from analysis.selector_quotes import ROOT, trials, load, store, stamp, clients, boundary, MissingQuote, parse_timestamp
from analysis.selector_quote_results import adjusted
from analysis.dec29_premarket import gap, LIMITS

PAIR = ("QQQ","SPY")
FOLDER = ROOT/"premarket-0909"


def capture():
    _,_,paths = trials()
    sessions = {s["date"]:s for s in load(ROOT/"calendar.json")}
    market = clients()[1]
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    FOLDER.mkdir(exist_ok=True)
    for days,_ in paths[1:]:
        for day,field,delta in ((days[0],"open",timedelta(minutes=21)),
                                (days[20],"close",timedelta(seconds=5))):
            at = stamp(sessions[day],field)-delta
            path = FOLDER/(day+".json")
            if not path.exists():
                sleep(1)
                try:
                    data = dict(quotes=boundary(market,at,LIMITS,PAIR))
                except MissingQuote as exc:
                    data = dict(missing=str(exc))
                store(path,dict(at=at.isoformat(),**data))
            if load(path)["at"]!=at.isoformat():
                raise ValueError("Unexpected quote time")


def classify(prior, pre):
    for pair in (prior,pre):
        stamps = [parse_timestamp(pair[s]["time"]) for s in PAIR]
        if (max(stamps)-min(stamps)).total_seconds()>LIMITS["max_skew_seconds"]:
            return "missing"
    low,high = gap(prior,pre,"QQQ")
    return "ahead" if low>0 else "behind" if high<0 else "overlap"


def relative(entry, exit_quotes, fee):
    def gross(symbol):
        return exit_quotes[symbol]["bid"]/entry[symbol]["ask"]*(10000-fee)/(10000+fee)
    return 100*(gross("QQQ")-gross("SPY"))


def results():
    plan,bars,paths = trials()
    raw = {s:load(ROOT/(s+".json")) for s in PAIR}
    dates = sorted(bars["SPY"])
    for (previous,_),(days,schedule) in zip(paths,paths[1:]):
        day,end = days[0],days[20]
        if dates[dates.index(day)-1]!=previous[-1]:
            raise ValueError("Gap between samples")
        prior = load(ROOT/(previous[-1]+".json"))["quotes"]
        pre = load(FOLDER/(day+".json")).get("quotes")
        close = load(FOLDER/(end+".json")).get("quotes")
        label = classify(prior,pre) if pre else "missing"
        entry = load(ROOT/(day+".json"))["quotes"]
        def scaled(quotes,d):
            return {s:adjusted(quotes[s],raw[s][d],bars[s][d]) for s in PAIR}
        outcome = relative(scaled(entry,day),scaled(close,end),plan["cost_bps_each_fill"]) if close else None
        yield day,label,schedule[day][0],outcome


def summarize(rows):
    for label in ("ahead","behind","overlap","missing"):
        subset = [r for r in rows if r[1]==label]
        scored = [r[3] for r in subset if r[3] is not None]
        print(label,len(subset),len(scored))
        if scored:
            print("wins, mean, median",sum(g>0 for g in scored),mean(scored),median(scored))
            if len(scored)>1:
                print("drop one",mean(sorted(scored)[:-1]),mean(sorted(scored)[1:]))


if __name__=="__main__":
    capture()
    rows = list(results())
    summarize(rows)
    print("Selector chose QQQ")
    summarize([r for r in rows if r[2]=="QQQ"])
