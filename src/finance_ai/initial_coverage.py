"""Read-only coverage of initial trial openings, including days with no worker log."""
from contextlib import closing
from datetime import timedelta
import json
import sqlite3

from pathlib import Path
from .afternoon_breadth import load
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import isoformat, parse_timestamp


def audit(db, state, calendar, now):
    plan = json.loads(state["plan_json"])
    armed = parse_timestamp(state["armed_at"])
    rows = []
    for day in calendar:
        session = day["date"]
        if state["first_session"] and session > state["first_session"]:
            break
        opening = stamp(day, "open")
        start = opening + timedelta(minutes=plan["entry_window_start_minutes_after_open"])
        end = opening + timedelta(minutes=plan["entry_window_end_minutes_after_open"])
        if start < armed or end >= now:
            continue
        args = state["trial_id"], session
        decision = db.execute("SELECT target,status FROM paper_trial_decisions WHERE trial_id=? AND execution_session=?", args).fetchone()
        orders, fills = db.execute("""SELECT count(*),count(CASE WHEN filled_qty>0 THEN 1 END)
            FROM paper_trial_orders WHERE trial_id=? AND execution_session=?""", args).fetchone()
        blocks = db.execute("SELECT status FROM paper_trial_blocks WHERE trial_id=? AND session=? ORDER BY status", args)
        polls = db.execute("SELECT count(*) FROM ingestion_runs WHERE started_at BETWEEN ? AND ?",
                           (isoformat(start), isoformat(end))).fetchone()[0]
        target = ("cash" if decision[0] is None else decision[0]) if decision else "no decision"
        rows.append(dict(session=session, window_start=isoformat(start), window_end=isoformat(end), poll_starts=polls, target=target,
                         decision_status=decision[1] if decision else None, orders=orders,
                         orders_with_fills=fills, blocks=[r[0] for r in blocks]))
    return rows


def local_rows(database_path, calendar_path, trial_id, now):
    payload = load(calendar_path)
    with closing(sqlite3.connect(Path(database_path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        state = db.execute("SELECT * FROM paper_trials WHERE trial_id=?", (trial_id,)).fetchone()
        if not state or payload["trial"] != trial_id or payload["armed"] != state["armed_at"]:
            raise ValueError("Calendar belongs to another trial")
        calendar = payload["sessions"]
        dates = [r["date"] for r in calendar]
        if not dates or dates != sorted(set(dates)) or dates[-1] > payload["through"]:
            raise ValueError("Invalid calendar")
        if state["status"] != "armed" and not state["first_session"]:
            raise ValueError("No confirmed first session for inactive trial")
        return audit(db, state, calendar, now), payload["through"]
