"""Compare same-second archived IEX and SIP quotes under identical trial gates."""
from datetime import datetime
from statistics import mean,median
from types import SimpleNamespace

from analysis.dbc_opening_quotes import paired,SYMBOLS
from analysis.dbc_seconds import collect,NY,ROOT,read


def differences(iex,sip):
    for t in sorted(iex.keys() & sip.keys()):
        def premium(symbol,field):
            def price(book):
                quote = book[t][symbol]
                return quote["ap"] if field=="ask" else (quote["bp"]+quote["ap"])/2
            return 10000*(price(iex)/price(sip)-1)
        dbc,spy = (premium(s,"ask") for s in SYMBOLS)
        yield dict(dbc=dbc,spy=spy,relative=dbc-spy,
                   midpoint=premium("DBC","mid")-premium("SPY","mid"))


def archive(feed,start,plan):
    folder = ROOT if feed=="sip" else ROOT/feed
    streams = {}
    for s in SYMBOLS:
        name = ("" if s=="DBC" else s+"-")+start.date().isoformat()+".json"
        if not (folder/name).is_file():
            raise ValueError("Missing archive")
        streams[s] = collect(SimpleNamespace(feed=feed),start,600,plan["max_quote_age_seconds"],s)
    return paired(streams,start,600,plan)[0]


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    rows = []
    for day in (14,15,16,17,18,21,22):
        start = datetime(2026,12,day,9,35,tzinfo=NY)
        iex,sip = (archive(feed,start,plan) for feed in ("iex","sip"))
        same = list(differences(iex,sip))
        rows.extend(same)
        print(day,len(same),len(iex)-len(same),len(sip)-len(same),
              round(mean(r["relative"] for r in same),3),flush=True)
    for key in ("dbc","spy","relative","midpoint"):
        values = [r[key] for r in rows]
        absolute = sorted(map(abs,values))
        print(key,len(values),*[round(x,4) for x in
              (mean(values),median(values),absolute[(95*len(values)-1)//100],max(absolute))])
