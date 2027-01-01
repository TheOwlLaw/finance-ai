"""Prospective DBC relative weakness predictions. Never places orders."""
from statistics import mean
import sys
import numpy as np
from analysis.breadth_forward import (Path, evidence, load, digest, PIN, stamp,
                                      utc_now, publish, sleep, timedelta)
from analysis.dbc_peer_move import ALL, residual

ROOT = Path("research_runs/peer-forward-v1")
RULE = digest(dict(calendar=PIN,names=list(ALL),history=63,threshold=-1,
                   prediction="DBC below SPY open to close",version=1))


def moves(data):
    dates, bars = data
    return np.array([[100*(bars[s][d]["c"]/bars[s][d]["o"]-1)
                      for s in ALL] for d in dates])


def report(root, online=False):
    reg = load(Path(__file__).with_name("breadth_registration.json"))
    if digest(reg)!=PIN:
        raise ValueError("Calendar changed")
    cal = reg["calendar"]
    rows = []
    for i in range(127,190):
        now = utc_now()
        day = cal[i]
        deadline = stamp(day,"open")
        if now<stamp(cal[i-1],"close")+timedelta(minutes=20):
            break
        def get(key, days, cutoff=None):
            return evidence(root,key,days,list(ALL),now,online,cutoff,folder=ROOT,pin=RULE)
        data = get(day["date"],cal[i-64:i],deadline)
        row = dict(session=day["date"],call="missed" if now>=deadline else "pending")
        rows.append(row)
        if data is None:
            continue
        x = moves(data)
        _, z = residual(x[:-1],x[-1])
        call = "weak" if z<=-1 else "other"
        path = root/ROOT/(day["date"]+"-call.json")
        if online and not path.exists() and utc_now()<deadline:
            saved = dict(rule=RULE,call=call,z=z,at=utc_now().isoformat())
            if utc_now()<deadline:
                publish(path,saved)
        if not path.exists():
            continue
        saved = load(path)
        from finance_ai.timeutils import parse_timestamp
        seen = parse_timestamp(load(root/ROOT/(day["date"]+".json"))["observed"])
        at = parse_timestamp(saved["at"])
        if (saved["rule"]!=RULE or saved["call"]!=call or abs(saved["z"]-z)>1e-8
                or not seen<=at<deadline or at>utc_now()):
            raise ValueError("Invalid prediction")
        row.update(call=call,z=round(z,3))
        result = get(day["date"]+"-score",[day])
        if result:
            v = moves(result)[0]
            row["gap_pp"] = float(v[0]-v[1])
    return rows


def summary(rows):
    groups = {}
    for call in ("weak","other"):
        gaps = [r["gap_pp"] for r in rows if r["call"]==call and "gap_pp" in r]
        groups[call] = dict(scored=len(gaps),below=sum(g<0 for g in gaps),
                            mean_pp=round(mean(gaps),4) if gaps else None)
    return dict(groups=groups,missed=sum(r["call"]=="missed" for r in rows))


if __name__=="__main__":
    watch = "--watch" in sys.argv
    while True:
        try:
            rows = report(Path.cwd(),watch)
            print(utc_now(),summary(rows),rows[-1:],flush=True)
            if len(rows)==63 and all(r["call"]=="missed" or "gap_pp" in r for r in rows):
                if watch:
                    publish(ROOT/"finished.json",dict(rule=RULE,rows=rows))
                break
        except Exception as exc:
            if not watch:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if not watch:
            break
        sleep(600)
