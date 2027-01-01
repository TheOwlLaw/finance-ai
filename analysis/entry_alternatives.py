"""Audit the Dec 29 selection against fixed, post-fill counterfactuals."""
import json
from pathlib import Path
from analysis.news_exits import n
from analysis.purchase_quotes import normalize, point_reason
from finance_ai.strategy_experiment import choose_target, normalize_bars
from finance_ai.storage import Database

TRIAL = "momentum-forward-paper-v1"
PIN = "4cc4b303ac134a587c473511587996125b4b44e9709eec33690b41bb42eeb09f"
FILE = Path("research_runs/entry-alternatives/20261229.json")
START = n.parse_timestamp("2026-12-29T14:36Z")
END = START+120*n.MIN


def ranking(evidence,plan):
    strategy = plan["strategy"]
    days = evidence["required_sessions"]
    names = strategy["symbols"]
    if (n.digest(evidence)!=PIN or evidence["plan_hash"]!=n.digest(plan)
            or days!=sorted(set(days)) or len(days)!=127 or days[-1]!="2026-12-28"
            or n.parse_timestamp(evidence["created_at"])>=START):
        raise ValueError("Invalid decision evidence")
    _,prices = normalize_bars(evidence["bars"],names,plan["benchmark"])
    history = {s:[prices[s][d]["c"] for d in days] for s in names}
    if choose_target(history,strategy)!=evidence["target"]:
        raise ValueError("Cannot reproduce selection")
    return sorted([(s,100*(p[-1]/p[0]-1)) for s,p in history.items()],key=lambda x:(-x[1],x[0]))


def compare(ranks,raw,fee):
    first,last = [{s:normalize(raw[key].get(s)) for s,_ in ranks} for key in ("first","last")]
    def growth(s):
        return last[s]["bid"]/first[s]["ask"]*(1-fee)/(1+fee)
    rows = []
    for s,score in ranks:
        status = "pass"
        for label,quotes,t in (("Entry",first,START),("Exit",last,END)):
            for name in ("SPY",s):
                reason = point_reason(quotes,name,t)
                if reason!="pass":
                    status = f"{label} {name} {reason}"
                    break
            if status!="pass":
                break
        gap = 100*(growth(s)-growth("SPY")) if status=="pass" else None
        rows.append({"Fund":s,"126 sessions (%)":round(score,3),"2h vs SPY (pp)":round(gap,4) if gap is not None else None,"Quotes":status})
    return rows


def report(root,database,plan,market=None):
    with Database(database).connect() as c:
        row = c.execute("SELECT evidence_json FROM paper_trial_signals WHERE trial_id=? AND manifest_hash=?",(TRIAL,PIN)).fetchone()
    if not row:
        raise ValueError("No archived selection")
    ranks = ranking(json.loads(row[0]),plan)
    names = [s for s,_ in ranks if s!="SPY"]
    path = root/FILE
    if market is not None and not path.exists():
        n.publish(path,dict(pin=PIN,first=n.latest(market,START,names),last=n.latest(market,END,names)))
    raw = n.load(path)
    if raw["pin"]!=PIN or n.digest(raw)!="e3882bda4625ce54b1f0cf5f9807f7ae968895fe47a5e619bc849e5d3b4d594c":
        raise ValueError("Wrong trial")
    return compare(ranks,raw,plan["cost_bps_each_fill"]/10000)
