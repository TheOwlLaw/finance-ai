"""Research only. Score rejected Form 4 names against their own prior relative moves."""
from pathlib import Path
from statistics import mean,median
from datetime import timedelta
from analysis.form4_constraints import screens, assess
from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import utc_now,parse_timestamp

ROOT = Path("research_runs/form4-rejected-moves")


def score(day,prior,names,raw):
    dates = sorted(prior)+[day]
    if len(dates)!=6 or dates!=sorted(set(dates)) or not names or "SPY" in names or len(set(names))!=len(names):
        raise ValueError("Invalid sample")
    prices = {s:daily_prices(raw.get(s,[])) for s in [*names,"SPY"]}
    if sorted(prices["SPY"])!=dates:
        raise ValueError("Missing benchmark sessions")
    def growth(s,d):
        bar = prices[s][d]
        return bar["c"]/bar["o"]
    gaps,changes,missing = [],[],[]
    for s in names:
        if sorted(prices[s])!=dates:
            missing.append(s)
            continue
        spreads = [100*(growth(s,d)-growth("SPY",d)) for d in dates]
        gaps.append(spreads[-1])
        changes.append(spreads[-1]-mean(spreads[:-1]))
    return dict(date=day,total=len(names),covered=len(gaps),missing=missing,
                wins=sum(x>1e-9 for x in gaps),gap=mean(gaps) if gaps else None,
                median=median(gaps) if gaps else None,change=mean(changes) if changes else None)


def review(root,market=None):
    from analysis.chip_overnight import daily
    calendar = {s["date"]:s for s in load(root/daily.ROOT/"calendar.json")}
    rows = []
    for day,prior,evidence in screens(root):
        names = sorted(s for s,data in evidence.items() if assess(s,**data)["Result"]!="Review")
        if not names:
            continue
        due = stamp(calendar[day],"close")+timedelta(minutes=30)
        path = root/ROOT/(day+".json")
        if utc_now()<due:
            continue
        if not path.exists():
            if market is None:
                continue
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            raw = {s:market.daily_bars(s,min(prior),day+"T23:59:59Z") for s in [*names,"SPY"]}
            score(day,prior,names,raw)
            publish(path,dict(names=names,raw=raw,at=utc_now().isoformat()))
        saved = load(path)
        if saved["names"]!=names or not due<=parse_timestamp(saved["at"])<=utc_now():
            raise ValueError("Changed sample")
        rows.append(score(day,prior,names,saved["raw"]))
    return rows



if __name__=="__main__":
    print(review(Path.cwd(),clients()[1]))
