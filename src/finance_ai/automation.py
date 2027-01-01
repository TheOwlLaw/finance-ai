from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .execution import PaperExecutionService
from .timeutils import parse_timestamp, utc_now


@dataclass(frozen=True)
class AutomationPolicy:
    enabled: bool
    categories: tuple[str, ...]
    min_confidence: float
    order_notional: float
    max_daily_orders: int
    max_daily_notional: float
    max_concurrent_positions: int
    cooldown_seconds: int
    max_hold_seconds: int
    stop_loss_pct: float = 0.01


def entry_session_block(clock, now, hold_seconds):
    """Reserve five minutes after the scheduled exit for polling and processing."""
    if clock.get("is_open") is not True:
        return "market is closed"
    observed = parse_timestamp(clock.get("timestamp"))
    close = parse_timestamp(clock.get("next_close"))
    if not observed or not close or abs((observed-now).total_seconds()) > 30:
        return "unverified broker session clock"
    remaining = (close - max(observed, now)).total_seconds()
    if remaining <= hold_seconds + 300:
        return "insufficient session time for event holding period and exit buffer"
    return None


class AutomaticPaperPilot:
    """Deterministic, bounded paper pilot. It never accepts a live broker endpoint."""

    def __init__(self, database, execution: PaperExecutionService, policy: AutomationPolicy) -> None:
        self.database = database
        self.execution = execution
        self.policy = policy

    def run_once(self, now: datetime | None = None) -> dict:
        current = now or utc_now()
        started = utc_now()
        entries = exits = rejected = 0
        details: dict = {}
        if not self.policy.enabled or not self.execution.armed:
            result = {"status": "disabled", "entries": 0, "exits": 0, "rejected": 0}
            self.database.record_automation_run(started, result["status"], 0, 0, 0, result)
            return result
        if self.execution.broker.BASE_URL != self.execution.PAPER_HOST:
            raise ValueError("automatic pilot requires the Alpaca paper endpoint")
        if not self.database.providers_healthy():
            self.database.freeze_for_provider_failure()
            result = {"status": "frozen", "entries": 0, "exits": 0, "rejected": 0,
                      "reason": "provider health failure"}
            self.database.record_automation_run(started, result["status"], 0, 0, 0, result)
            return result

        self.database.clear_execution_freeze_if_reason("official provider health failure")

        reconciliation = self.execution.reconcile()
        details["reconciliation"] = reconciliation
        if reconciliation["status"] != "ok" or self.database.execution_frozen():
            result = {"status": "frozen", "entries": 0, "exits": 0, "rejected": 0,
                      "reason": "reconciliation freeze"}
            self.database.record_automation_run(started, result["status"], 0, 0, 0, result)
            return result
        self.database.sync_managed_positions(current, self.policy.max_hold_seconds)

        for position in self.database.managed_positions_for_monitor():
            exit_reason = None
            if position["exit_due_at"] <= current.isoformat():
                exit_reason = "time_exit"
            elif self.database.position_catalyst_exhausted(position["entry_intent_id"]):
                exit_reason = "catalyst_exhausted"
            else:
                try:
                    price, observed_at = self.execution.market_data.latest_trade(position["symbol"])
                    move = price / float(position["entry_price"]) - 1
                    signed_move = move if position["side"] == "buy" else -move
                    if signed_move <= -self.policy.stop_loss_pct:
                        exit_reason = "stop_loss"
                except Exception:
                    exit_reason = None
            if not exit_reason:
                continue
            try:
                intent_id = self.database.create_exit_intent(position, current)
                outcome = self.execution.approve_and_submit(intent_id, "phase4-policy")
                if outcome["status"] == "submitted":
                    self.database.mark_position_exit_pending(position["id"], intent_id, exit_reason)
                    exits += 1
                else:
                    rejected += 1
            except Exception:
                rejected += 1

        day_start = current.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        usage = self.database.automation_usage(day_start)
        candidates = self.database.automation_candidates(current, self.policy.categories, self.policy.min_confidence)
        directions: dict[str, set[str]] = {}
        for candidate in candidates:
            directions.setdefault(candidate["symbol"], set()).add(candidate["label"])
        for candidate in candidates:
            reasons: list[str] = []
            if len(directions[candidate["symbol"]]) > 1:
                reasons.append("conflicting active theses")
            if usage["orders"] >= self.policy.max_daily_orders:
                reasons.append("daily order cap reached")
            if usage["notional"] + self.policy.order_notional > self.policy.max_daily_notional:
                reasons.append("daily notional cap reached")
            if usage["open_positions"] + entries >= self.policy.max_concurrent_positions:
                reasons.append("concurrent position cap reached")
            cooldown_start = datetime.fromtimestamp(current.timestamp() - self.policy.cooldown_seconds,
                                                    tz=current.tzinfo)
            if self.database.symbol_in_cooldown(candidate["symbol"], cooldown_start):
                reasons.append("symbol cooldown active")
            if reasons:
                self.database.record_automation_decision(candidate["thesis_id"], current, "NO_ACTION", reasons)
                rejected += 1
                continue
            try:
                clock = self.execution.broker.clock()
                block = entry_session_block(clock, utc_now(), self.policy.max_hold_seconds)
                if block:
                    self.database.record_automation_decision(candidate["thesis_id"], current, "NO_ACTION", [block])
                    rejected += 1
                    continue
                intent_id = self.execution.draft_from_thesis(candidate["thesis_id"], self.policy.order_notional)
                outcome = self.execution.approve_and_submit(intent_id, "phase4-policy")
                decision = "SUBMITTED" if outcome["status"] == "submitted" else "NO_ACTION"
                self.database.record_automation_decision(candidate["thesis_id"], current, decision,
                                                         outcome.get("reasons", []), intent_id)
                if decision == "SUBMITTED":
                    entries += 1
                    usage["orders"] += 1
                    usage["notional"] += self.policy.order_notional
                else:
                    rejected += 1
            except Exception as exc:
                self.database.record_automation_decision(candidate["thesis_id"], current, "ERROR",
                                                         [f"{type(exc).__name__}: {exc}"])
                rejected += 1
        result = {"status": "ok", "entries": entries, "exits": exits, "rejected": rejected}
        self.database.record_automation_run(started, result["status"], entries, exits, rejected, details)
        return result
