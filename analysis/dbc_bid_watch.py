"""One-session read-only IEX sampling experiment. No order or ledger writes."""
import math
import time
from datetime import datetime, timezone
from pathlib import Path

from analysis.forecast_watch import publish
from finance_ai.config import Settings
from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.storage import Database
from finance_ai.timeutils import parse_timestamp, utc_now
from finance_ai.trial_ledger import read_trial_snapshot

CLOSE = datetime(2026, 12, 29, 21, tzinfo=timezone.utc)
DIRECTORY = Path("research_runs/dbc-bid-watch")
TRIAL = "momentum-forward-paper-v1"


def estimate(row, snap, now):
    report = snap["report"]
    plan = snap["plan"]
    if (now >= CLOSE or now.date() != CLOSE.date() or report["status"] != "armed"
            or report["first_session"] != "2026-12-29" or report["stop_reason"]
            or row.get("plan") != report["plan_hash"] or "error" in row):
        return None
    book = report["books"]["strategy"]
    quantity = book["positions"].get("DBC", 0)
    bid, ask = row["bid"], row["ask"]
    stamp = parse_timestamp(row["quote"])
    if (set(book["positions"]) != {"DBC"} or not stamp or not quantity > 0
            or not 0 < bid <= ask or not math.isfinite(ask)
            or not 0 <= (now - stamp).total_seconds() <= plan["max_quote_age_seconds"]
            or (ask-bid)*20000/(ask+bid) > plan["max_spread_bps"]):
        return None
    value = quantity * bid + book["cash"]
    return value if math.isfinite(value) else None


def run():
    cfg = Settings.from_env()
    db = Database(cfg.database_path)
    data = AlpacaMarketData(cfg.alpaca_api_key, cfg.alpaca_secret_key, "iex")
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    counts = dict(samples=0, valid=0, gaps=0, covered=0, errors=0)
    while utc_now().date() == CLOSE.date() and utc_now() < CLOSE:
        row = {}
        try:
            snap = read_trial_snapshot(db, TRIAL)
            report = snap["report"]
            if report["status"] != "armed":
                break
            mark = parse_timestamp(report["latest_mark_at"])
            bid, ask, stamp = data.latest_quote("DBC")
            if not all(map(math.isfinite, (bid, ask))):
                raise ValueError()
            row.update(bid=bid, ask=ask, quote=stamp.isoformat(), plan=report["plan_hash"])
            now = utc_now()
            valid = estimate(row, snap, now) is not None
            gap = mark is not None and (now-mark).total_seconds() >= 300
            row.update(mark=report["latest_mark_at"], accepted=valid, gap=gap)
            counts["valid"] += valid
            counts["gaps"] += gap
            counts["covered"] += gap and valid
        except Exception as exc:
            row = {"error": type(exc).__name__}
            counts["errors"] += 1
        counts["samples"] += 1
        row.update(sampled=utc_now().isoformat(), **counts)
        publish(DIRECTORY/(row["sampled"].replace(":", "")+".json"), row)
        print(row["sampled"], counts, row.get("error", ""), flush=True)
        time.sleep(20)


if __name__ == "__main__":
    run()
