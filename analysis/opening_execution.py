"""Read-only attribution for the initial pair of paper purchases."""
from math import isfinite
from pathlib import Path
from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients, Settings
from finance_ai.inventory_quotes import boundary
from finance_ai.storage import Database
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now
from finance_ai.trial_ledger import read_trial_snapshot
from finance_ai.trial_qqq import DELAY, midpoint

LABELS = ("Feed", "Quote age", "Claim to completion", "Fill vs completion midpoint")


def effects(prices, quantity, budget, leg):
    if (len(prices) != 5 or leg not in ("strategy", "control")
            or not all(isfinite(v) and v > 0 for v in (*prices, quantity, budget))):
        raise ValueError("Invalid opening comparison")
    scale = (1 if leg == "strategy" else -1) * 100 * quantity / budget
    return {k: scale * (a-b) for k, a, b in zip(LABELS, prices, prices[1:])}


def lookup(root, market, symbol, when, plan, now):
    if now < when + DELAY or market.feed != "sip":
        raise ValueError("Delayed SIP required")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"], max_skew_seconds=plan["max_mark_skew_seconds"])
    key = digest(["sip", symbol, when.isoformat(), limits])
    path = root / "research_runs/opening-execution-v1" / (key + ".json")
    if not path.exists():
        q = boundary(market, when, limits, [symbol])[symbol]
        midpoint(q, when, plan)
        publish(path, dict(key=key, quote=q, checked=now.isoformat()))
    saved = load(path)
    if saved["key"] != key or not when + DELAY <= parse_timestamp(saved["checked"]) <= now:
        raise ValueError("Invalid saved observation")
    q = saved["quote"]
    return midpoint(q, when, plan), (when - parse_timestamp(q["time"])).total_seconds()


def run():
    db = Database(Settings.from_env().database_path)
    snap = read_trial_snapshot(db, "momentum-forward-paper-v1")
    plan = snap["plan"]
    orders = [o for o in snap["orders"] if o["execution_session"] == snap["report"]["first_session"]
              and o["filled_qty"] > 0]
    if (len(orders) != 2 or {o["leg"] for o in orders} != {"strategy", "control"}
            or any(o["status"] != "filled" or o["side"] != "buy" for o in orders)):
        raise ValueError("Expected two completed opening buys")
    _, market = clients()
    now = utc_now()
    totals = dict.fromkeys(LABELS, 0.)
    for o in orders:
        with db.connect() as c:
            row, = c.execute("SELECT quoted_at, claimed_at FROM paper_trial_quotes WHERE client_order_id=?",
                             (o["client_order_id"],)).fetchall()
        times = [parse_timestamp(t) for t in (*row, o["filled_at"])]
        q = o["fill_comparison"]
        if q["feed"] != "iex" or times != sorted(times) or times[-1] + DELAY > now:
            raise ValueError("Check chronology, data delay and source")
        refs = [lookup(Path.cwd(), market, o["symbol"], t, plan, now) for t in times]
        prices = [(q["bid"] + q["ask"]) / 2, *(v for v, age in refs), o["filled_avg_price"]]
        parts = effects(prices, o["filled_qty"], plan["initial_cash_each_leg"], o["leg"])
        print(o["symbol"], prices, "SIP ages", [age for v, age in refs], parts)
        for k in totals:
            totals[k] += parts[k]
    print("Percentage points", totals, "sum", sum(totals.values()))


if __name__ == "__main__":
    run()
