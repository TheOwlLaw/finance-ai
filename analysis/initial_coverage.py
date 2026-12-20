"""Read-only coverage of initial trial openings, including days with no worker log."""
from contextlib import closing
from datetime import timedelta
import json
import sqlite3

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import isoformat, parse_timestamp, utc_now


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
        rows.append(dict(session=session, poll_starts=polls, target=target,
                         decision_status=decision[1] if decision else None, orders=orders,
                         orders_with_fills=fills, blocks=[r[0] for r in blocks]))
    return rows


def main():
    broker, _ = clients()
    now = parse_timestamp(broker.clock()["timestamp"])
    if abs((utc_now()-now).total_seconds()) > 30:
        raise ValueError("Broker clock mismatch")
    uri = Settings.from_env().database_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        state = db.execute("SELECT * FROM paper_trials WHERE trial_id=?",
                           ("momentum-forward-paper-v1",)).fetchone()
        if not state or state["status"] != "armed":
            raise ValueError("Expected armed trial")
        first = parse_timestamp(state["armed_at"]).astimezone(NY).date().isoformat()
        calendar = broker.calendar(first, now.astimezone(NY).date().isoformat())
        for row in audit(db, state, calendar, now):
            print(row)


if __name__ == "__main__":
    main()
