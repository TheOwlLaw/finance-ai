"""Historical controls at fixed times, independent of news eligibility."""
from pathlib import Path
from analysis import delayed_news_baseline as chips
from analysis.news_break_even import BASE, NAMES, n
from analysis.news_selection import strong_pick, stronger_leads
from analysis.news_forward import summary

SAMPLES = [
    (n.ROOT/"earlier-clock", ["NVDA"], 4, "cf5351626219716f6cea7d4de5c509f624962fa9690deeffda06f5f7500ffe29"),
    (chips.BASE, chips.NAMES, 4, "e78ed68584b2db98a902d6eb89f11b17efa27d65762a66ff2c5c2db6780f3e48"),
    (BASE, NAMES, 94, "16f97d530c65b54eeced0ae492307442d7c2f743c08543fe9f3da2990090be22"),
]


def rows(data, names, offset):
    for d in data:
        t = n.stamp(d["day"],"open")+offset*n.MIN
        for s in names:
            r = {"Session":d["day"]["date"],"Ticker":s,"Start UTC":(t+50*n.MIN).isoformat()}
            if any(len(d["bars"][key]) < 6 for key in (s,"SPY")):
                yield dict(r,Status="Missing")
                continue
            x = n.signal(d["bars"],s,t)
            r["Signal (pp)"] = round(x,4)
            r["Pick"] = s if x>0 else "SPY"
            out = n.result(d["quotes"],s,t,x)
            if out["status"]!="measured":
                yield dict(r,Status="Unpaired")
                continue
            r["Stock net vs SPY (pp)"] = round(out["stock_net_pp"],4)
            r["Pick net vs SPY (pp)"] = round(out["rule_pp"],4)
            yield dict(r,Status="Measured")


def study(records):
    measured = [r for r in records if r["Status"]=="Measured"]
    result = stronger_leads(measured)
    days = sorted({r["Session"] for r in measured})
    scores = [stronger_leads([r for r in measured if r["Session"]!=day])["score"]
              for day in days if len(days)>1]
    return dict(total=len(records), measured=len(measured), days=len(days),
                missing=sum(r["Status"]=="Missing" for r in records),
                unavailable_strong=sum(r["Status"]=="Unpaired" and strong_pick(r)!="SPY" for r in records),
                original_picks=sum(r["Pick"]!="SPY" for r in measured),
                original=summary(measured), filtered=result,
                omit_day=(min(scores),max(scores)) if scores else None)


def report(root):
    for folder,names,offset,pin in SAMPLES:
        data = [n.load(p) for p in sorted((root/folder).glob("*.json"))]
        if n.digest(data)!=pin:
            raise ValueError("Changed price archive")
        yield folder.name, study(list(rows(data,names,offset)))


if __name__=="__main__":
    for item in report(Path.cwd()):
        print(item)
