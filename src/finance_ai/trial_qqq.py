"""Read-only QQQ midpoint reference for shared paper valuations."""
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path

from .afternoon_breadth import load
from .inventory_quotes import boundary
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now

ROOT = Path("research_runs/trial-qqq-v1")
DELAY = timedelta(minutes=16)


def marks(snapshot, now):
    if snapshot["report"].get("comparison_status") != "measured":
        return []
    selected = {}
    first = None
    previous = None
    for row in snapshot["comparison_marks"]:
        at = parse_timestamp(row["observed_at"])
        date = row["execution_session"]
        if not at or at.astimezone(NY).date().isoformat() != date or (previous and at < previous):
            raise ValueError("Invalid paper chronology")
        previous = at
        if at + DELAY > now:
            continue
        if first is None:
            first = row
        # The final available valuation of each completed session, including early closes.
        if datetime.fromisoformat(date+"T16:16").replace(tzinfo=NY) <= now:
            selected[date] = row
    if not first:
        return []
    return [first]+[r for r in selected.values() if r["observed_at"] != first["observed_at"]]


def midpoint(quote, at, plan):
    bid, ask = quote["bid"], quote["ask"]
    stamp = parse_timestamp(quote["time"])
    if (not stamp or not 0 < (at-stamp).total_seconds() <= plan["max_quote_age_seconds"]
            or not 0 < bid <= ask or not isfinite(ask)
            or 20000*(ask-bid)/(ask+bid) > plan["max_spread_bps"]):
        raise ValueError("Invalid QQQ reference")
    return (bid+ask)/2


def series(root, snapshot, now, market=None, publish=None):
    rows = marks(snapshot,now)
    if not rows:
        return [], 0
    plan = snapshot["plan"]
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],max_skew_seconds=plan["max_mark_skew_seconds"])
    points, missing = [], 0
    for i, row in enumerate(rows):
        at = parse_timestamp(row["observed_at"])
        key = digest([plan,row,"QQQ","sip"])
        path = root/ROOT/(key+".json")
        if not path.exists() and market is not None:
            if market.feed != "sip":
                raise ValueError("Expected SIP")
            from .inventory_quotes import MissingQuote
            try:
                q = boundary(market,at,limits,("QQQ",))["QQQ"]
                midpoint(q,at,plan)
                publish(path,dict(key=key,quote=q))
            except MissingQuote:
                pass
        if not path.exists():
            if i == 0:
                return [], len(rows)
            missing += 1
            continue
        record = load(path)
        if record["key"] != key:
            raise ValueError("Reference mismatch")
        values = (row["strategy_equity"],row["control_equity"],midpoint(record["quote"],at,plan))
        if not all(isfinite(v) and v>0 for v in values):
            raise ValueError("Invalid valuation")
        if i == 0:
            initial = values
        points.append(dict(time=row["observed_at"], **{
            label:100*(v/base-1) for label,v,base in zip(("Momentum","SPY","QQQ"),values,initial)}))
    return points, missing


def refresh(root):
    from analysis.forecast_watch import publish
    from .config import Settings
    from .providers.alpaca_data import AlpacaMarketData
    from .storage import Database
    from .trial_ledger import read_trial_snapshot
    cfg = Settings.from_env()
    snap = read_trial_snapshot(Database(cfg.database_path),"momentum-forward-paper-v1")
    if snap["report"].get("comparison_status") != "measured":
        return "awaiting shared valuation"
    data = AlpacaMarketData(cfg.alpaca_api_key,cfg.alpaca_secret_key,feed="sip")
    points, missing = series(root,snap,utc_now(),data,publish)
    return dict(points=len(points),missing=missing)


if __name__ == "__main__":
    import sys
    from time import sleep
    while utc_now() < parse_timestamp("2027-04-02T00:00:00Z"):
        try:
            print(utc_now(),refresh(Path.cwd()),flush=True)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
