"""Read-only first-entry checks. Stop after entry or at calendar expiry."""
from contextlib import closing
from datetime import timedelta
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import sleep

from analysis.next_entry_check import inspect, window
from finance_ai.afternoon_breadth import load
from finance_ai.config import Settings
from finance_ai.entry_report import readiness
from finance_ai.timeutils import parse_timestamp, utc_now

TRIAL = "momentum-forward-paper-v1"


def upcoming(days, now):
    for a,b in zip(days,days[1:]):
        due, opening = window([a,b],a["date"],b["date"])
        if now < opening-timedelta(minutes=5):
            return due, opening
    return None


def refresh(root, due, opening, now, plan):
    if not due <= now < opening-timedelta(minutes=5):
        return "outside"
    path = root/"logs"/opening.strftime("entry-%Y%m%d.log")
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        text = path.read_text(encoding="utf-8-sig")
        lines = text.splitlines()
        # A malformed header cannot establish the session. Never guess its dates.
        if not lines:
            raise ValueError("Missing session header")
        header = json.loads(lines[0])
        if parse_timestamp(header["due"]) != due or parse_timestamp(header["opening"]) != opening:
            raise ValueError("Different session")
        has_report = len(lines)>1 and lines[-1].startswith("{")
        if has_report:
            try:
                json.loads(lines[-1])
            except json.JSONDecodeError:
                # Keep a torn tail for audit. Never reuse the preceding pass.
                if text.endswith("\n"):
                    raise
                has_report = False
        if has_report:
            note, preview = readiness(root,opening.isoformat(),now,plan)
            last = parse_timestamp(json.loads(lines[-1])["checked"])
            if preview and (now < opening-timedelta(minutes=10) or last >= opening-timedelta(minutes=10)):
                return "current"
            if now-last < timedelta(minutes=2):
                return "recent"
    else:
        with path.open("x",encoding="utf8") as f:
            print(json.dumps(dict(due=due.isoformat(),opening=opening.isoformat())),file=f)
    result = inspect(due.date().isoformat(),opening)
    checked = utc_now()
    if result["status"] == "not_awaiting_first_entry":
        return "done"
    if not now <= checked < opening:
        return "expired"
    # A missing final newline must never fuse two broker reports.
    with path.open("a+b") as f:
        f.seek(-1, os.SEEK_END)
        separator = b"" if f.read(1)==b"\n" else b"\n"
        payload = json.dumps(dict(checked=checked.isoformat(),**result)).encode("ascii")
        f.write(separator+payload+b"\n")
        f.flush()
        os.fsync(f.fileno())
    readiness(root,opening.isoformat(),checked,plan)
    return result["status"]


def tick(root):
    calendar = load(root/"research_runs/initial-coverage-calendar.json")
    uri = Settings.from_env().database_path.resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        row = db.execute("SELECT status,first_session,armed_at,plan_json FROM paper_trials WHERE trial_id=?",(TRIAL,)).fetchone()
    if not row or row[0]!="armed" or row[1]:
        return "done"
    if calendar["trial"]!=TRIAL or calendar["armed"]!=row[2]:
        raise ValueError("Wrong calendar")
    now = utc_now()
    pair = upcoming(calendar["sessions"],now)
    return refresh(root,*pair,now,json.loads(row[3])) if pair else "done"


if __name__ == "__main__":
    last = None
    while True:
        try:
            state = tick(Path.cwd())
        except Exception as exc:
            state = type(exc).__name__
        if state != last:
            print(utc_now().isoformat(),state,flush=True)
        if state=="done" or "--watch" not in sys.argv:
            break
        last = state
        sleep(60)
