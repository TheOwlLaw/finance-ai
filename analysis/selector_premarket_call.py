"""Prospective Dec 29 comparison using only the archived 09:09 Eastern observation."""
from analysis.dec29_premarket import TIMES, OPEN, report


def decision(observations, now):
    signals = [r for r in observations if r["Fund"]=="QQQ" and r["Time UTC"]==TIMES[-1].strftime("%H:%M")]
    if not signals:
        return "Pending" if now<OPEN else "Unavailable"
    if len(signals)!=1:
        raise ValueError("Ambiguous signal")
    return {"Ahead":"QQQ","Behind":"SPY","Overlapping spreads":"QQQ",
            "No qualifying pair":"Unavailable"}[signals[0]["Relative to SPY"]]


def comparison(root, now, rows):
    pick = decision(report(root,now),now)
    output = []
    if pick in ("SPY","QQQ"):
        for row in rows:
            if row["Status"]!="Measured":
                continue
            gap = row["QQQ vs SPY (pp)"]
            output.append({"Session":row["Session"],"Fund":pick,
                           "vs SPY (pp)":gap if pick=="QQQ" else 0.,
                           "vs original QQQ (pp)":-gap if pick=="SPY" else 0.})
    return pick,output
