"""Retrospective sensitivity only. Update time plus delay substitutes for unknown receipt."""
from pathlib import Path
from statistics import mean
from analysis.headline_tags import retrieve, scan, watchlist, parse_timestamp
from analysis.news_continuation import clients, stamp, score, MIN
from finance_ai.afternoon_breadth import load, store

ROOT = Path("research_runs/mention-replay-v1")
DELAYS = (1,5)


def events(rows, names, opening, close, delay):
    picks = {}
    for r in rows:
        created, updated = (parse_timestamp(r[k]) for k in ("created_at","updated_at"))
        if not created or not updated or created>updated:
            continue
        at = updated+delay*MIN
        start = at.replace(second=0,microsecond=0)+MIN
        if at<opening or at>created+15*MIN or start+37*MIN>close:
            continue
        matches = list(scan([r],names))
        if len(matches)!=1 or matches[0][1]=="other_watchlist":
            continue
        key = matches[0]
        picks[key] = min(start,picks.get(key,start))
    return picks


def replay(picks, bars):
    for (s,group),start in picks.items():
        raw = {k:[b for b in bars[k] if start<=parse_timestamp(b["t"])<start+37*MIN]
               for k in (s,"SPY")}
        if any(len(series)<37 for series in raw.values()):
            yield group,s,None,False
            continue
        first,after = score(raw,s,start)
        yield group, s, after if first>0 else -after if first<0 else 0., first!=0


def summarize(results):
    for delay in DELAYS:
        for group in ("outside","direct"):
            days = [[(v,active) for g,s,v,active in day[delay] if g==group] for day in results]
            missing = sum(v is None for day in days for v,a in day)
            days = [[(v,a) for v,a in day if v is not None] for day in days]
            days = [day for day in days if day]
            print(delay,group,"incomplete",missing)
            if not days:
                print(delay,group,"empty")
                continue
            def net(bp):
                return [mean(v-4*bp/100*active for v,active in day) for day in days]
            print(delay,group,"days",len(days),"pairs",sum(map(len,days)),
                  "positive gross days",sum(v>0 for v in net(0)),
                  "equal day pp at 0/2/5 bp", [round(mean(net(bp)),4) for bp in (0,2,5)])


def main():
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    names = set(watchlist(Path.cwd()))
    ROOT.mkdir(exist_ok=True,parents=True)
    results = []
    for session in broker.calendar("2026-12-14","2026-12-28"):
        opening,close = [stamp(session,k) for k in ("open","close")]
        path = ROOT/(session["date"]+".json")
        if not path.exists():
            rows = retrieve(market,(opening-15*MIN).isoformat(),close.isoformat())
            symbols = {s for d in DELAYS for s,g in events(rows,names,opening,close,d)}
            bars = market.adjusted_minutes_batch(sorted(symbols|{"SPY"}),opening.isoformat(),close.isoformat())
            store(path,dict(rows=rows,bars=bars))
        saved = load(path)
        results.append({d:list(replay(events(saved["rows"],names,opening,close,d),saved["bars"]))
                        for d in DELAYS})
        print(session["date"],len(saved["rows"]),len(results[-1][1]),flush=True)
    summarize(results)


if __name__=="__main__":
    main()
