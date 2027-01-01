"""Check the original RSP call against its pre-exit quote snapshot."""
from statistics import mean
from datetime import timedelta
from finance_ai.afternoon_report import check_quotes, describe, ROOT, at, digest, load, parse_timestamp
from finance_ai.afternoon_history import ROOT as HISTORY, verify

DAY = "2026-12-29"
AUDIT = "d3b2e75bcfd32b8bd9a246b39ef6ef9c2baa61df92a58de8f9e3e3a3f3110c7e"
PIN = "4957140fe727254edfd7983e8aa0b35e60949e7055ce30b4b4dd005380690bd1"


def context(rows,leaders):
    out = []
    for threshold in sorted({6,leaders}):
        for benchmark in ("SPY","QQQ"):
            gaps = [10000*(r["returns"]["RSP"]-r["returns"][benchmark])
                    for r in rows if r["status"]=="measured" and r["leaders"]>=threshold]
            out.append({"Sectors ahead":f"{threshold}+","Benchmark":benchmark,
                        "Sessions":len(gaps),"RSP wins":sum(g>0 for g in gaps),
                        "Mean gap (bp)":round(mean(gaps),2) if gaps else None,
                        "Without best (bp)":round((sum(gaps)-max(gaps))/(len(gaps)-1),2) if len(gaps)>1 else None})
    return out


def report(root,now):
    audit = load(root/ROOT/"noon-entry.audit")
    path = root/ROOT/(DAY+".json")
    call = load(path)
    checked = parse_timestamp(audit["checked"])
    if (digest(audit)!=AUDIT or digest(call)!=audit["call"] or checked>now
            or not at(DAY,"13:00")+timedelta(minutes=16)<=checked<at(DAY,"15:50")):
        raise ValueError("Changed entry snapshot")
    check_quotes(audit["entry"],at(DAY,"13:00"))
    out = path.with_suffix(".score.json")
    result = load(out) if out.exists() else None
    row = describe(DAY,call,result,now)
    if row["Status"]=="Measured" and result["first"]!=audit["entry"]:
        raise ValueError("Entry changed since capture")
    rows = []
    for p in sorted((root/HISTORY).glob("????-??-??.json")):
        r = load(p)
        verify(r,p.stem)
        rows.append(r)
    if digest(rows)!=PIN:
        raise ValueError("History changed")
    return row,context(rows,row["Sectors ahead"])
