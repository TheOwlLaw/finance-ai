"""Read only the current opening's local preflight. Never authorize an order."""
from datetime import timedelta
import json
from zoneinfo import ZoneInfo

from .timeutils import parse_timestamp

NY = ZoneInfo("America/New_York")
CHECKS = {
    "account_matches": "account identity",
    "account_active": "account status",
    "execution_enabled": "execution controls",
    "account_usd": "account currency",
    "within_daily_loss_limit": "daily loss limit",
    "buying_power_sufficient": "combined buying power",
    "order_and_position_limits_sufficient": "order and position limits",
    "candidate_assets_fractionable": "fractional trading",
    "no_existing_candidate_exposure": "existing positions or orders",
    "no_unresolved_trial_orders": "unresolved trial orders",
}


def summary(root, next_open, now, plan):
    return readiness(root, next_open, now, plan)[0]


def readiness(root, next_open, now, plan):
    """Return a display note and, only after passing checks, a dated preview."""

    opening = parse_timestamp(next_open).astimezone(NY)
    path = root/"logs"/opening.strftime("entry-%Y%m%d.log")
    if now >= opening:
        return None, None
    recheck = opening - timedelta(minutes=10)
    deadline = opening - timedelta(minutes=5)
    if not path.exists():
        if now >= deadline:
            return ("warning", "No pre-open readiness record found. Check the paper worker."), None
        return None, None
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    first = json.loads(lines[0])
    due = parse_timestamp(first["due"])
    if parse_timestamp(first["opening"]) != opening or not due < opening:
        raise ValueError("Unexpected preflight window")
    if len(lines) == 1 or not lines[-1].startswith("{"):
        if now >= due + timedelta(minutes=10):
            return ("warning", "No completed readiness check found. Review the worker before entry."), None
        if now >= due:
            return ("caption", "Waiting for the readiness check result."), None
        return ("caption", "Readiness check scheduled for " + due.astimezone(NY).strftime("%b %d at %H:%M %Z")), None
    report = json.loads(lines[-1])
    checked = parse_timestamp(report["checked"])
    if (not due <= checked <= now or parse_timestamp(report["next_open"]) != opening or
            report["signal_session"] != due.astimezone(NY).date().isoformat() or
            report["quote"] != "pending_entry_window"):
        raise ValueError("Unverified preflight")
    failed = report["failed"]
    if report["status"] == "preflight_blocked" and failed:
        return ("warning", "Readiness check blocked by " + ", ".join(CHECKS[k] for k in failed) + "."), None
    if report["status"] != "preflight_passed" or failed != []:
        raise ValueError("Conflicting checks")
    target = report["target"]
    if target is not None and target not in plan["strategy"]["symbols"]:
        raise ValueError("Unexpected candidate")
    if checked < recheck <= now:
        if now >= deadline:
            return ("warning", "No recent pre-open recheck found. The earlier pass is stale. "
                    "Check the paper worker before entry."), None
        return ("caption", "Waiting for the final pre-open account check."), None
    note = "caption", (f"Preliminary selection · {target or 'Cash'} against {plan['benchmark']}. "
                       f"Account checks passed {checked.astimezone(NY):%b %d at %H:%M %Z}. "
                       "Quotes and trading limits will be checked again at entry.")
    return note, dict(target=target, signal_session=report["signal_session"])


def order_note(orders, history):
    """Prefer current ledger evidence over cached opening history."""
    from .paper_trial import TERMINAL
    unresolved = [o for o in orders if o["status"] not in TERMINAL]
    if unresolved:
        planned = sum(o["status"] == "planned" and not o.get("broker_order_id") for o in unresolved)
        fills = sum(float(o["filled_qty"]) > 0 for o in unresolved)
        return "warning", (f"Unresolved paper orders | {planned} planned locally, "
                           f"{len(unresolved)-planned} awaiting broker confirmation or completion, "
                           f"{fills} with recorded fills. Check the order table before taking action.")
    if orders:
        if not any(float(o["filled_qty"]) > 0 for o in orders):
            return "warning", "All recorded paper orders closed without a fill."
        return None
    if history:
        last = history[-1]
        if last["orders"] or last["orders_with_fills"]:
            return None
        if last["target"] == "no decision":
            return "warning", (f"{last['session']} | Entry window passed without a recorded decision or order. "
                               f"Recorded portfolio checks in this window = {last['window_marks']}.")
    return None

def awaiting_entry(orders):
    from .paper_trial import TERMINAL
    return all(o["status"] in TERMINAL and float(o["filled_qty"]) == 0 for o in orders)
