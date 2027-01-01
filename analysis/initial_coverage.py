"""Read-only coverage of initial trial openings, including days with no worker log."""
from contextlib import closing
from datetime import timedelta
import sqlite3

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.initial_coverage import audit
from finance_ai.afternoon_breadth import store
from pathlib import Path
from uuid import uuid4
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp, utc_now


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
        through = (now.astimezone(NY).date() + timedelta(days=90)).isoformat()
        calendar = broker.calendar(first, through)
        if not calendar:
            raise ValueError("Empty calendar")
        path = Path("research_runs/initial-coverage-calendar.json")
        path.parent.mkdir(exist_ok=True)
        temp = path.with_suffix("." + uuid4().hex + ".tmp")
        store(temp, dict(trial=state["trial_id"], armed=state["armed_at"], sessions=calendar,
                         through=through, observed=now.isoformat()))
        temp.replace(path)
        for row in audit(db, state, calendar, now):
            print(row)


if __name__ == "__main__":
    main()
