"""Exploratory five-session study of publicly filed Berkshire purchases."""
from hashlib import sha256
from analysis.berkshire_forms import ROOT, INDEX, collect, load, store
from finance_ai.strategy_experiment import digest
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import normalize_bars
from finance_ai.timeutils import parse_timestamp
from finance_ai.strategy_experiment import NY
from statistics import mean, median

PRICES = ROOT/"adjusted.json"
SYMBOLS = ("SPY","SIRI","VRSN","OXY","LEN","LEN.B")


def panel():
    if not PRICES.exists():
        broker,market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        days = [r["date"] for r in broker.calendar("2025-01-02","2026-12-18")]
        raw = market.daily_bars_batch(SYMBOLS,days[0],days[-1]+"T23:59:59Z")
        store(PRICES,dict(days=days,raw=raw))
    data = load(PRICES)
    days,bars = normalize_bars(data["raw"],SYMBOLS,"SPY")
    if days != data["days"]:
        raise ValueError("Calendar mismatch")
    return days,bars


def windows(rows,days):
    through = {}
    for day,key,symbols in sorted(rows):
        sample = [d for d in days if d>day][:5]
        if len(sample)<5:
            yield key,"pending",None
        elif any(through.get(s,"")>=sample[0] for s in symbols):
            yield key,"overlap",None
        else:
            through.update(dict.fromkeys(symbols,sample[-1]))
            yield key,"measured",(sample[0],sample[-1],symbols)


def gap(bars,window,cost):
    start,end,symbols=window
    def value(s,fee):
        return bars[s][end]["c"]/bars[s][start]["o"]*(10000-fee)/(10000+fee)
    return 100*(mean(value(s,cost) for s in symbols)-value("SPY",10))


def disclosures():
    rows = collect()
    meta=load(INDEX)["filings"]["recent"]
    accepted=dict(zip(meta["accessionNumber"],meta["acceptanceDateTime"]))
    fingerprint = digest({
        k: [day, accepted[k], sha256((ROOT / (k + ".txt")).read_bytes()).hexdigest()]
        for day, k, _, _ in rows
    })
    if fingerprint != "edbc7ec70f7bb0bdd0c3af8b00f16fd1c506a6809b2510e843926419f7955208":
        raise ValueError("Filing sample changed. Review share classes before replay.")
    signals=[]
    for day,key,label,symbol in rows:
        if label!="purchase":
            continue
        date=max(day,parse_timestamp(accepted[key]).astimezone(NY).date().isoformat())
        symbols=(symbol,)
        if symbol in ("LEN","LEN, LEN.B"):
            symbols=("LEN","LEN.B")
        signals.append((date,key,symbols))
    return signals


def main():
    signals = disclosures()
    days,bars=panel()
    measured=[]
    for key,status,window in windows(signals,days):
        if window:
            measured.append(window)
        print(key,status,window,[round(gap(bars,window,f),3) for f in (10,50)] if window else "")
    delayed = [shift(w, days) for w in measured]
    paired = [(w,d) for w,d in zip(measured,delayed) if d]
    for name, group in [("base", measured), ("paired", [w for w,d in paired]),
                        ("delayed", [d for w,d in paired])]:
        if group:
            summarize(bars, name, group)


def shift(window, days):
    start, end, symbols = window
    last = days.index(end) + 1
    if last < len(days):
        return days[days.index(start)+1], days[last], symbols


def summarize(bars, name, measured):
    for fee in (10,50):
        values=[gap(bars,w,fee) for w in measured]
        print(name,fee,len(values),sum(v>0 for v in values),round(median(values),3),round(mean(values),3))


if __name__=="__main__":
    main()
