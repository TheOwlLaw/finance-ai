"""Pre-open absolute move forecasts. No orders or writes to the observer."""
import sqlite3
from datetime import timedelta
from pathlib import Path
from statistics import mean, median
from time import sleep

from analysis.impact_calibration import FUNDS, MINUTE, move, stamp
from finance_ai.afternoon_breadth import load, store, digest
from finance_ai.form4_forward import clients
from finance_ai.timeutils import parse_timestamp, utc_now

ROOT = Path("research_runs/impact-forward-v1")
FIRST, LAST = "2026-12-29", "2027-01-28"


def prices(market, days):
    raw = market.adjusted_minutes_batch(FUNDS, days[0]["date"], days[-1]["date"]+"T23:59:59Z")
    out = {}
    for s in FUNDS:
        out[s] = {parse_timestamp(b["t"]): float(b["o"]) for b in raw[s]}
        if len(out[s]) != len(raw[s]):
            raise ValueError("Duplicate print")
    return out


def forecast(history, day, bars):
    dates = [d["date"] for d in history]
    if len(dates) != 10 or dates != sorted(set(dates)) or dates[-1] >= day["date"]:
        raise ValueError("Need ten prior sessions")
    rows = []
    for s in FUNDS:
        for h in (3600, 14400):
            for k in range(1, int((stamp(day,"close")-stamp(day,"open"))/MINUTE)-h//60):
                values = [move(bars[s], d, k*MINUTE, h) for d in history]
                valid = [v for v in values if v is not None]
                if len(valid) >= 8:
                    rows.append([s, h, k, median(valid), values[-1], len(valid)])
    return rows


def events(day):
    with sqlite3.connect("file:data/rapid_events.sqlite3?mode=ro", uri=True) as db:
        return db.execute("""
            SELECT estimated_at,symbol,i.horizon_seconds,expected_abs_move_low,expected_abs_move_high
            FROM impact_estimates i JOIN reaction_schedule r USING(event_id)
            WHERE r.horizon_seconds=-1 AND symbol IN (?,?,?,?) AND estimated_at LIKE ?
            ORDER BY estimated_at,i.event_id""", (*FUNDS,day["date"]+"%")).fetchall()


def score(call, bars, estimates):
    day = call["day"]
    if parse_timestamp(call["registered"]) >= stamp(day,"open"):
        raise ValueError("Late forecast")
    mid = {}
    for when,s,h,low,high in estimates:
        t = parse_timestamp(when)
        k = (t-stamp(day,"open"))//MINUTE+1
        mid.setdefault((s,h,k), (low+high)/2)
    pairs = {}
    outcomes = []
    for s,h,k,pred,last,n in call["rows"]:
        actual = move(bars[s],day,k*MINUTE,h)
        outcomes.append(actual)
        if actual is None:
            continue
        for name,other in (("previous",last), ("event",mid.get((s,h,k)))):
            if other is not None:
                pairs.setdefault(f"{s}/{h}/{name}", []).append(
                    (abs(actual-pred)*10000,abs(actual-other)*10000))
    report = {key: dict(count=len(v), median_mae_bp=mean(a for a,b in v),
                        comparator_mae_bp=mean(b for a,b in v)) for key,v in pairs.items()}
    return dict(pin=digest(call), outcomes=outcomes, estimates=estimates, report=report)


def cycle(calendar, market):
    now = utc_now()
    for i,d in enumerate(calendar):
        date = d["date"]
        if not FIRST <= date <= LAST:
            continue
        start = stamp(d,"open")
        path = ROOT/f"{date}.json"
        result = ROOT/f"{date}-result.json"
        if start-timedelta(hours=12) <= now < start and not path.exists():
            history = calendar[i-10:i]
            rows = forecast(history,d,prices(market,history))
            at = utc_now()
            if not rows or at >= start:
                raise ValueError("No timely forecasts")
            store(path,dict(day=d,registered=at.isoformat(),history=history,rows=rows))
            print(date,"registered",len(rows),flush=True)
        if path.exists() and not result.exists() and now >= stamp(d,"close")+16*MINUTE:
            call = load(path)
            if call["day"] != d:
                raise ValueError("Session mismatch")
            data = score(call,prices(market,[d]),events(d))
            if not data["report"]:
                raise ValueError("No marks")
            store(result,data)
            print(date,data["report"],flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True,exist_ok=True)
    broker,market = clients()
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    calendar = broker.calendar("2026-12-01",LAST)
    while utc_now() < parse_timestamp("2027-01-30T00:00Z"):
        try:
            cycle(calendar,market)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        try:
            from analysis.chip_daily import refresh
            print(utc_now(),"chip attention",refresh(Path.cwd(),broker,market),flush=True)
        except Exception as exc:
            print(utc_now(),"chip attention",type(exc).__name__,flush=True)
        try:
            from analysis.chip_rotation import report as rotation
            print(utc_now(),"chip rotation",rotation(Path.cwd(),market),flush=True)
        except Exception as exc:
            print(utc_now(),"chip rotation",type(exc).__name__,flush=True)
        try:
            from analysis.chip_overnight import report as overnight
            print(utc_now(),"chip overnight",overnight(Path.cwd(),market),flush=True)
        except Exception as exc:
            print(utc_now(),"chip overnight",type(exc).__name__,flush=True)
        try:
            from analysis.relative_risk_forward import review as risk_review
            print(utc_now(),"relative risk",risk_review(Path.cwd(),market),flush=True)
        except Exception as exc:
            print(utc_now(),"relative risk",type(exc).__name__,flush=True)
        try:
            from analysis.form4_rejected_moves import review as rejected_moves
            print(utc_now(),"Form 4 rejected sessions",len(rejected_moves(Path.cwd(),market)),flush=True)
        except Exception as exc:
            print(utc_now(),"Form 4 rejected sessions",type(exc).__name__,flush=True)
        sleep(300)
