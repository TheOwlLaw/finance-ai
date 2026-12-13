from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal,ROUND_DOWN
import hashlib
from typing import Protocol

from .models import IntentSide, IntentStatus, OrderIntent
from .timeutils import parse_timestamp, utc_now


class PaperBroker(Protocol):
    name: str
    BASE_URL: str

    def account(self) -> dict: ...
    def clock(self) -> dict: ...
    def asset(self, symbol: str) -> dict: ...
    def positions(self) -> list[dict]: ...
    def open_orders(self) -> list[dict]: ...
    def recent_orders(self) -> list[dict]: ...
    def submit_market_notional(self, symbol: str, side: str, notional: float, client_order_id: str) -> dict: ...
    def submit_market_quantity(self, symbol: str, side: str, quantity: str, client_order_id: str) -> dict: ...
    def cancel_order(self, broker_order_id: str) -> None: ...


@dataclass(frozen=True)
class PaperRiskLimits:
    max_order_notional: float
    max_position_notional: float
    max_daily_loss: float
    max_quote_age_seconds: int = 15


class PaperExecutionService:
    PAPER_HOST = "https://paper-api.alpaca.markets"

    def __init__(self, database, broker: PaperBroker, market_data, limits: PaperRiskLimits,
                 armed: bool = False, kill_switch: bool = False) -> None:
        self.database = database
        self.broker = broker
        self.market_data = market_data
        self.limits = limits
        self.armed = armed
        self.kill_switch = kill_switch

    def draft_from_thesis(self, thesis_id: int, notional: float) -> int:
        thesis = self.database.thesis_for_execution(thesis_id)
        if thesis is None or thesis["label"] not in {"LONG_CANDIDATE", "SHORT_CANDIDATE"}:
            raise ValueError("only directional candidate theses can create intents")
        now = utc_now()
        expires_at = parse_timestamp(thesis["expires_at"])
        if expires_at is None or expires_at <= now:
            raise ValueError("thesis is expired")
        side = "buy" if thesis["label"] == "LONG_CANDIDATE" else "sell"
        key_material = f"rapid-event:{thesis_id}:{side}:{notional:.2f}".encode("utf-8")
        intent = OrderIntent(
            hashlib.sha256(key_material).hexdigest()[:32], thesis_id, thesis["symbol"],
            IntentSide(side),
            notional, now, expires_at,
        )
        return self.database.create_order_intent(intent)

    def risk_check(self, intent: OrderIntent) -> tuple[bool, list[str], dict]:
        reasons: list[str] = []
        context: dict = {}
        if self.broker.BASE_URL != self.PAPER_HOST:
            reasons.append("broker endpoint is not the Alpaca paper host")
        if not self.armed:
            reasons.append("paper execution is disabled")
        if self.kill_switch or self.database.execution_frozen():
            reasons.append("execution kill switch is active")
        if intent.status is not IntentStatus.DRAFT:
            reasons.append("intent is not awaiting approval")
        if intent.expires_at <= utc_now():
            reasons.append("intent expired")
        if intent.intent_kind=='entry' and intent.notional > self.limits.max_order_notional:
            reasons.append("order notional exceeds limit")

        account = self.broker.account()
        context["account_status"] = account.get("status")
        if account.get("trading_blocked") or account.get("account_blocked"):
            reasons.append("paper account is blocked")
        equity = float(account.get("equity", 0))
        last_equity = float(account.get("last_equity", equity))
        context["daily_pnl"] = equity - last_equity
        if context["daily_pnl"] <= -self.limits.max_daily_loss:
            reasons.append("daily loss limit reached")
        buying_power = float(account.get("buying_power", account.get("cash", 0)))
        context["buying_power"] = buying_power
        if intent.intent_kind == "entry" and intent.side.value == "buy" and intent.notional > buying_power:
            reasons.append("insufficient paper buying power")

        clock = self.broker.clock()
        if not clock.get("is_open"):
            reasons.append("market is closed")
        asset = self.broker.asset(intent.symbol)
        if not asset.get("tradable"):
            reasons.append("asset is not tradable")
        if intent.intent_kind == "entry" and intent.side.value == "sell" and not asset.get("shortable"):
            reasons.append("asset is not shortable")

        positions = self.broker.positions()
        current = next((position for position in positions if position.get("symbol") == intent.symbol), None)
        position_value = abs(float(current.get("market_value", 0))) if current else 0.0
        context["position_notional"] = position_value
        if intent.intent_kind=='exit':
            try:
                quantity=self._exit_quantity(intent)
                context['exit_quantity']=quantity
                available=float(current.get('qty',0)) if current else 0.0
                correct_direction=(available>0 and intent.side.value=='sell') or (available<0 and intent.side.value=='buy')
                if not correct_direction or float(quantity)>abs(available)+1e-8:
                    reasons.append('exit quantity exceeds the matching broker position')
            except ValueError as exc:
                reasons.append(str(exc))
        if intent.intent_kind == "entry" and position_value + intent.notional > self.limits.max_position_notional:
            reasons.append("position notional would exceed limit")
        if intent.intent_kind == 'entry':
            with self.database.connect() as connection:
                if connection.execute('SELECT 1 FROM paper_trial_reservations WHERE symbol=?',(intent.symbol,)).fetchone():
                    reasons.append('symbol is reserved by a prospective paper trial')
        if any(order.get("symbol") == intent.symbol for order in self.broker.open_orders()):
            reasons.append("an open order already exists for this symbol")

        price, observed_at = self.market_data.latest_trade(intent.symbol)
        context.update(price=price, quote_observed_at=observed_at.isoformat())
        if (utc_now() - observed_at).total_seconds() > self.limits.max_quote_age_seconds:
            reasons.append("latest market price is stale")
        return not reasons, reasons, context

    def _exit_quantity(self,intent: OrderIntent) -> str:
        with self.database.connect() as connection:
            position=connection.execute('SELECT * FROM managed_paper_positions WHERE id=?',(intent.parent_position_id,)).fetchone()
            if not position or position['status'] not in ('open','exit_pending') or position['symbol']!=intent.symbol:
                raise ValueError('exit requires a matching open managed position')
            expected='sell' if position['side']=='buy' else 'buy'
            if intent.side.value!=expected:
                raise ValueError('exit side does not reduce its managed position')
            prior=connection.execute('''SELECT b.filled_qty FROM order_intents i
                JOIN broker_orders b ON b.intent_id=i.id WHERE i.intent_kind='exit' AND i.parent_position_id=?''',
                (intent.parent_position_id,)).fetchall()
        quantity=Decimal(str(position['quantity']))-sum((Decimal(str(row['filled_qty'] or 0)) for row in prior),Decimal('0'))
        if not quantity.is_finite() or quantity<=0:
            raise ValueError('managed exit has no remaining quantity')
        quantity=quantity.quantize(Decimal('.000000001'),rounding=ROUND_DOWN)
        if quantity<=0:
            raise ValueError('managed exit quantity is below supported precision')
        return str(quantity)

    def approve_and_submit(self, intent_id: int, approved_by: str) -> dict:
        intent = self.database.order_intent(intent_id)
        if intent is None:
            raise ValueError("order intent does not exist")
        try:
            allowed, reasons, context = self.risk_check(intent)
        except Exception as exc:
            reasons = [f"risk check unavailable: {type(exc).__name__}"]
            self.database.record_risk_check(intent_id, utc_now(), False, reasons, {})
            self.database.transition_intent(intent_id, IntentStatus.ERROR, utc_now(), str(exc))
            raise
        self.database.record_risk_check(intent_id, utc_now(), allowed, reasons, context)
        if not allowed:
            self.database.transition_intent(intent_id, IntentStatus.REJECTED, utc_now(), "; ".join(reasons))
            return {"status": "rejected", "reasons": reasons}
        self.database.transition_intent(intent_id, IntentStatus.APPROVED, utc_now(), approved_by=approved_by)
        if intent.intent_kind == 'entry':
            with self.database.connect() as connection:
                reserved=connection.execute('SELECT 1 FROM paper_trial_reservations WHERE symbol=?',(intent.symbol,)).fetchone()
            if reserved:
                self.database.transition_intent(intent_id,IntentStatus.ERROR,utc_now(),'symbol reserved before submission')
                return {'status':'rejected','reasons':['symbol reserved before submission']}
        try:
            if intent.intent_kind=='exit':
                order=self.broker.submit_market_quantity(intent.symbol,intent.side.value,context['exit_quantity'],intent.idempotency_key)
            else:
                order = self.broker.submit_market_notional(
                    intent.symbol, intent.side.value, intent.notional, intent.idempotency_key,
                )
            self.database.record_broker_order(intent_id, order, utc_now())
            self.database.transition_intent(intent_id, IntentStatus.SUBMITTED, utc_now())
            self.database.create_trade_dossier(intent_id, utc_now())
            return {"status": "submitted", "broker_order_id": order.get("id")}
        except Exception as exc:
            self.database.transition_intent(intent_id, IntentStatus.ERROR, utc_now(), str(exc))
            raise

    def reconcile(self) -> dict:
        account = self.broker.account()
        positions, orders, open_orders = self.broker.positions(), self.broker.recent_orders(), self.broker.open_orders()
        result = self.database.reconcile_broker_state(account, positions, orders, utc_now(), open_orders)
        return result

    def cancel(self, intent_id: int) -> None:
        broker_order_id = self.database.broker_order_id(intent_id)
        if not broker_order_id:
            raise ValueError("intent has no broker order")
        self.broker.cancel_order(broker_order_id)
        self.database.transition_intent(intent_id, IntentStatus.CANCELED, utc_now())
