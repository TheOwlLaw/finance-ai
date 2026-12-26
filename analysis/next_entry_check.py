"""One read-only preflight for an explicitly selected session and next open."""
from datetime import timedelta
import json
import subprocess
import sys
from time import sleep

from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp, utc_now


def window(calendar, session, following):
    if [day["date"] for day in calendar] != [session, following]:
        raise ValueError("Expected consecutive sessions")
    return stamp(calendar[0], "close") + timedelta(minutes=17), stamp(calendar[1], "open")


def inspect(session, opening):
    result = subprocess.run([sys.executable, "-m", "finance_ai.cli", "trial-preflight"],
                            timeout=120, check=True, capture_output=True, text=True)
    report = json.loads(result.stdout)
    if report["status"] in ("preflight_passed", "preflight_blocked"):
        if report["signal_session"] != session or parse_timestamp(report["next_open"]) != opening:
            raise ValueError("Unexpected entry session")
        return dict(status=report["status"], signal_session=session, next_open=report["next_open"],
                    target=report["target"], failed=[k for k, v in report["checks"].items() if not v],
                    execution=report["execution"], quote=report["live_quote_check"])
    if report["status"] == "not_awaiting_first_entry":
        return {"status": report["status"]}
    raise ValueError("Unexpected preflight state")


def main(session, following):
    broker, _ = clients()
    due, opening = window(broker.calendar(session, following), session, following)
    print(json.dumps(dict(due=due.isoformat(), opening=opening.isoformat())), flush=True)
    while utc_now() < due:
        sleep(max(0, min(60, (due-utc_now()).total_seconds())))
    for _ in range(4):
        if utc_now() >= opening-timedelta(minutes=5):
            raise SystemExit("Preflight expired")
        try:
            report = inspect(session, opening)
        except (subprocess.SubprocessError, ValueError, KeyError) as exc:
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
            sleep(60)
            continue
        print(json.dumps(dict(checked=utc_now().isoformat(), **report)), flush=True)
        return
    raise SystemExit("Preflight unavailable")


if __name__ == "__main__":
    main(*sys.argv[1:])
