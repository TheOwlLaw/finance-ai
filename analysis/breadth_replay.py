"""Historical 63-session replays of the registered commodity filter."""
from pathlib import Path
from statistics import median
from analysis.breadth_forward import PIN, decide, digest, load, score
from analysis.commodity_breadth import panel

BASE = Path("research_runs/commodity-breadth")


def inputs():
    reg = load(Path(__file__).with_name("breadth_registration.json"))
    if digest(reg)!=PIN:
        raise ValueError("Changed registration")
    raw = load(BASE/"dec29.json")["daily"] | load(BASE/"rotation.json")["daily"]
    names = set(reg["peers"]+reg["strategy"]["symbols"])
    bars = panel(raw,names)
    dates = list(bars["SPY"])
    if any(list(v)!=dates for v in bars.values()) or dates[-1][:10]!="2026-12-28":
        raise ValueError("Unexpected session panel")
    return reg,dates,bars


def windows(reg,dates,bars):
    n = reg["strategy"]["lookback"]
    for i in range(n,len(dates)-22):
        pick = decide(reg,dates[i-n:i+1],bars)
        growth = {s:v[dates[i+22]]["o"]/v[dates[i+1]]["o"] for s,v in bars.items()}
        yield dates[i+1][:10],dates[i+22][:10],pick,growth


def trials(rows,fee):
    for i in range(len(rows)-42):
        block = rows[i:i+43:21]
        if any(a[1]!=b[0] for a,b in zip(block,block[1:])):
            raise ValueError("Discontinuous replay")
        result = score([(p,g) for _,_,p,g in block],fee)
        passive = result["SPY held"]
        veto = any(p["rotation"]!=p["filtered"] for _,_,p,_ in block)
        yield dict(start=block[0][0],end=block[-1][1],veto=veto,
                   lift=result["filtered"]-result["rotation"],
                   spy=result["filtered"]-result["benchmark"],
                   passive=result["filtered"]-passive)


def stats(rows):
    changed = [r for r in rows if r["veto"]]
    def wins(group):
        return sum(r["lift"]>0 and r["spy"]>0 for r in group)
    return dict(total=len(rows),changed=len(changed),passed=wins(changed),
                strict=sum(r["lift"]>0 and r["passive"]>0 for r in changed),
                lift=round(median(r["lift"] for r in changed),3) if changed else None,
                passive=round(median(r["passive"] for r in changed),3) if changed else None)


if __name__=="__main__":
    history = list(windows(*inputs()))
    for fee in (10,30):
        rows = list(trials(history,fee))
        print(fee,rows[0]["start"],rows[-1]["end"],stats(rows))
        for a,b in [("2016","2021"),("2022","2026")]:
            print(a,stats([r for r in rows if a<=r["start"][:4]<=r["end"][:4]<=b]))
        print("First nonoverlap",stats(rows[::63]))
