"""Forward lower-turnover companion to the pre-open chip comparison. No orders."""
from datetime import timedelta
from pathlib import Path
from analysis import chip_daily as daily
from finance_ai.insider_experiment import daily_prices

ROOT = Path("research_runs/chip-overnight-v1")
CALENDAR = "4633b6373d9a6a62eb09b16f1d11c427039c66738e9df89c05d9cdb5dd9f387b"
FUNDS = ("SOXX","SPY")


def replay(dates,targets,raw,bps=10):
    if not dates or sorted(set(dates))!=dates or len(targets)!=len(dates) or not 0<=bps<10000:
        raise ValueError("Invalid replay")
    prices = {s:daily_prices(raw[s]) for s in FUNDS}
    if any(sorted(series)!=dates for series in prices.values()):
        raise ValueError("Incomplete adjusted history")
    fee = bps/10000
    rows = []
    for leg,label in enumerate(("News rule","Trend alone","Hold SPY")):
        wealth,held,fills = 1.,None,0
        for date,choices in zip(dates,targets):
            pick = "SPY" if leg==2 else held if choices is None else choices[leg]
            if pick==held:
                continue
            if pick not in FUNDS:
                raise ValueError("Unexpected fund")
            if held:
                wealth *= prices[held][date]["o"]*(1-fee)
                fills += 1
            wealth /= prices[pick][date]["o"]*(1+fee)
            held = pick
            fills += 1
        if held:
            wealth *= prices[held][dates[-1]]["c"]*(1-fee)
            fills += 1
        rows.append({"Rule":label,"Return (%)":100*(wealth-1),"Fills incl. exit":fills})
    for r in rows:
        r["vs hold SPY (pp)"] = r["Return (%)"]-rows[-1]["Return (%)"]
    return rows


def sensitivity(dates, choices, bars):
    """Replace one changed decision with trend, preserving later carry and costs."""
    rows = replay(dates, choices, bars)
    gross = replay(dates, choices, bars, bps=0)
    def edge(results):
        return results[0]["Return (%)"] - results[1]["Return (%)"]
    cases = []
    for i, pick in enumerate(choices):
        if pick is None or pick[0] == pick[1]:
            continue
        alternative = choices.copy()
        alternative[i] = [pick[1], pick[1]]
        revised = replay(dates, alternative, bars)
        cases.append({"Replaced pick": dates[i], "vs trend (pp)": edge(revised),
                      "vs SPY (pp)": revised[0]["vs hold SPY (pp)"]})
    return dict(rows=rows, gross=edge(gross), net=edge(rows),
                cost_effect=edge(rows)-edge(gross), cases=cases)


def report(root,market=None):
    calendar = daily.load(root/daily.ROOT/"calendar.json")
    if daily.digest(calendar)!=CALENDAR:
        raise ValueError("Calendar changed")
    now = daily.utc_now()
    dates,choices,pins = [],[],[]
    for i,day in enumerate(calendar):
        date = day["date"]
        due = daily.stamp(day,"close")+timedelta(minutes=16)
        if not daily.FIRST<=date<=daily.LAST or now<due:
            continue
        dates.append(date)
        path = root/daily.ROOT/(date+".json")
        call = daily.load(path) if path.exists() else None
        if call is not None:
            daily.verify(call,day,[d["date"] for d in calendar[i-20:i]])
        pins.append(daily.digest(call))
        choices.append(None if call is None or call["group"]=="unusable" else call["targets"])
        prior = root/ROOT/(date+".json")
        if prior.exists() and daily.load(prior)["pins"]!=pins:
            raise ValueError("Previously scored decisions changed")
    if not dates:
        return None
    end = dates[-1]
    archive = root/ROOT/(end+".json")
    if not archive.exists() and market is not None:
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        bars = market.daily_bars_batch(FUNDS,dates[0],end+"T23:59:59Z")
        replay(dates,choices,bars)
        daily.publish(archive,dict(checked=now.isoformat(),pins=pins,bars=bars))
    if not archive.exists():
        return None
    saved = daily.load(archive)
    due = daily.stamp(next(d for d in calendar if d["date"]==end),"close")+timedelta(minutes=16)
    if saved["pins"]!=pins or not due<=daily.parse_timestamp(saved["checked"])<=now:
        raise ValueError("Unverified overnight comparison")
    return dict(end=end,sessions=len(dates),missing=choices.count(None),
                switches=sum(c is not None and c[0]!=c[1] for c in choices),
                **sensitivity(dates,choices,saved["bars"]))
