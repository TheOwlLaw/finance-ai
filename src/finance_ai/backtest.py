from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import math
from statistics import mean, pstdev

from .timeutils import ensure_utc


@dataclass(frozen=True)
class AsOfContext:
    decision_at: datetime

    def __post_init__(self):
        ensure_utc(self.decision_at)

    def require_available(self, available_at: datetime) -> None:
        ensure_utc(available_at)
        if available_at > self.decision_at:
            raise ValueError("future-poison data is unavailable as of the decision")


@dataclass(frozen=True)
class SimulatedOrder:
    symbol: str
    quantity: float
    decision_at: datetime


@dataclass(frozen=True)
class PointInTimeBar:
    symbol: str
    observed_at: datetime
    available_at: datetime
    price: float
    tradable: bool = True
    delisted: bool = False

    def __post_init__(self):
        ensure_utc(self.observed_at); ensure_utc(self.available_at)


class PointInTimeUniverse:
    def __init__(self, membership: dict[datetime, set[str]]):
        self.membership = membership

    def symbols_at(self, when: datetime) -> set[str]:
        ensure_utc(when)
        eligible = [timestamp for timestamp in self.membership if timestamp <= when]
        return set(self.membership[max(eligible)]) if eligible else set()


class PointInTimeLedger:
    """Small auditable kernel: decisions precede fills and missing assets remain cash."""

    def __init__(self, starting_cash: float, commission: float = 0, slippage_bps: float = 0):
        self.cash = float(starting_cash)
        self.commission = float(commission)
        self.slippage_bps = float(slippage_bps)
        self.positions: dict[str, float] = {}
        self.fills: list[dict] = []

    def fill_next_bar(self, order: SimulatedOrder, bar_at: datetime, price: float) -> dict:
        ensure_utc(order.decision_at); ensure_utc(bar_at)
        if bar_at <= order.decision_at:
            raise ValueError("fills must occur after the decision timestamp")
        if price <= 0 or order.quantity == 0:
            raise ValueError("invalid simulated fill")
        adjusted = price * (1 + (self.slippage_bps / 10_000) * (1 if order.quantity > 0 else -1))
        cost = adjusted * order.quantity + self.commission
        if cost > self.cash + 1e-8:
            raise ValueError("insufficient simulated cash")
        self.cash -= cost
        self.positions[order.symbol] = self.positions.get(order.symbol, 0) + order.quantity
        fill = {"symbol": order.symbol, "quantity": order.quantity, "decision_at": order.decision_at.isoformat(),
                "filled_at": bar_at.isoformat(), "price": adjusted, "commission": self.commission}
        self.fills.append(fill)
        return fill

    def manifest(self) -> str:
        return hashlib.sha256(json.dumps({"cash": self.cash, "positions": self.positions, "fills": self.fills},
                                         sort_keys=True).encode()).hexdigest()

    def mark_to_market(self, bars: list[PointInTimeBar], context: AsOfContext,
                       delisting_recovery: float | None = None) -> float:
        by_symbol = {bar.symbol: bar for bar in bars}
        value = self.cash
        for symbol, quantity in self.positions.items():
            bar = by_symbol.get(symbol)
            if bar is None:
                raise ValueError(f"missing price for held security {symbol}")
            context.require_available(bar.available_at)
            if bar.delisted:
                if delisting_recovery is None:
                    raise ValueError(f"delisting policy required for {symbol}")
                value += quantity * delisting_recovery
            else:
                value += quantity * bar.price
        return value


@dataclass(frozen=True)
class BacktestConfig:
    starting_cash: float = 100_000
    holdings: int = 10
    lookback_bars: int = 126
    rebalance_bars: int = 21
    commission: float = 0
    slippage_bps: float = 5
    benchmark: str = "SPY"


def performance_metrics(equity_curve: list[dict], fills: list[dict] | None = None,
                        periods_per_year: int = 252) -> dict:
    values = [float(row["equity"]) for row in equity_curve if float(row["equity"]) > 0]
    if not values:
        return {key: None for key in ("total_return", "cagr", "volatility", "sharpe", "sortino",
                                      "max_drawdown", "calmar", "hit_rate", "turnover")}
    returns = [values[index] / values[index - 1] - 1 for index in range(1, len(values))]
    total_return = values[-1] / values[0] - 1
    years = max(1 / periods_per_year, (len(values) - 1) / periods_per_year)
    cagr = (values[-1] / values[0]) ** (1 / years) - 1
    volatility = pstdev(returns) * math.sqrt(periods_per_year) if len(returns) > 1 else 0.0
    average = mean(returns) if returns else 0.0
    sharpe = average / pstdev(returns) * math.sqrt(periods_per_year) if len(returns) > 1 and pstdev(returns) else None
    downside = [min(0.0, value) for value in returns]
    downside_dev = math.sqrt(mean(value * value for value in downside)) if downside else 0.0
    sortino = average / downside_dev * math.sqrt(periods_per_year) if downside_dev else None
    peak, max_drawdown = values[0], 0.0
    for value in values:
        peak = max(peak, value)
        max_drawdown = min(max_drawdown, value / peak - 1)
    hit_rate = sum(value > 0 for value in returns) / len(returns) if returns else None
    traded = sum(abs(float(fill["quantity"]) * float(fill["price"])) for fill in fills or [])
    return {"total_return": total_return, "cagr": cagr, "volatility": volatility,
            "sharpe": sharpe, "sortino": sortino, "max_drawdown": max_drawdown,
            "calmar": cagr / abs(max_drawdown) if max_drawdown else None, "hit_rate": hit_rate,
            "turnover": traded / mean(values) if values and mean(values) else None}


class WalkForwardSplitter:
    def split(self, timestamps: list[datetime], train_fraction: float = 0.60,
              validation_fraction: float = 0.20) -> dict[str, tuple[datetime, datetime]]:
        ordered = sorted(set(timestamps))
        if len(ordered) < 5 or not 0 < train_fraction < 1 or not 0 < validation_fraction < 1 \
                or train_fraction + validation_fraction >= 1:
            raise ValueError("walk-forward split requires at least five timestamps and valid fractions")
        train_end = max(1, int(len(ordered) * train_fraction))
        validation_end = max(train_end + 1, int(len(ordered) * (train_fraction + validation_fraction)))
        return {"training": (ordered[0], ordered[train_end - 1]),
                "validation": (ordered[train_end], ordered[validation_end - 1]),
                "out_of_sample": (ordered[validation_end], ordered[-1])}


class MomentumBacktester:
    VERSION = "pit-momentum-v1"

    def run(self, bars: list[PointInTimeBar], universe: PointInTimeUniverse,
            config: BacktestConfig) -> dict:
        if config.lookback_bars < 2 or config.rebalance_bars < 1 or config.holdings < 1:
            raise ValueError("invalid backtest configuration")
        ordered_times = sorted({bar.observed_at for bar in bars})
        prices = {(bar.observed_at, bar.symbol): bar for bar in bars}
        ledger = PointInTimeLedger(config.starting_cash, config.commission, config.slippage_bps)
        curve: list[dict] = []
        decisions: list[dict] = []
        for index, when in enumerate(ordered_times):
            current = [bar for bar in bars if bar.observed_at == when]
            value = ledger.mark_to_market(current, AsOfContext(when)) if ledger.positions else ledger.cash
            benchmark_bar = prices.get((when, config.benchmark))
            curve.append({"observed_at": when.isoformat(), "equity": value,
                          "benchmark_price": benchmark_bar.price if benchmark_bar else None})
            if index < config.lookback_bars or index % config.rebalance_bars != 0 or index + 1 >= len(ordered_times):
                continue
            next_time = ordered_times[index + 1]
            eligible = universe.symbols_at(when)
            scores = []
            start_time = ordered_times[index - config.lookback_bars]
            for symbol in eligible:
                start, end, next_bar = prices.get((start_time, symbol)), prices.get((when, symbol)), prices.get((next_time, symbol))
                if not start or not end or not next_bar or not next_bar.tradable or next_bar.delisted:
                    continue
                AsOfContext(when).require_available(end.available_at)
                if start.price > 0:
                    scores.append((end.price / start.price - 1, symbol, next_bar))
            selected = [item for item in sorted(scores, reverse=True)[:config.holdings]]
            budget = max(0, value - config.commission * len(selected)) / (1 + config.slippage_bps / 10_000)
            targets = {symbol: budget / len(selected) / next_bar.price for _, symbol, next_bar in selected} if selected else {}
            deltas = [(symbol, targets.get(symbol, 0) - ledger.positions.get(symbol, 0))
                      for symbol in set(ledger.positions) | set(targets)]
            for symbol, delta in sorted(deltas, key=lambda item: (item[1] > 0, item[0])):
                if abs(delta) > 1e-12:
                    next_bar = prices.get((next_time, symbol))
                    if next_bar is None:
                        raise ValueError(f"missing next-bar price for {symbol}")
                    ledger.fill_next_bar(SimulatedOrder(symbol, delta, when), next_time, next_bar.price)
            decisions.append({"decision_at": when.isoformat(), "fill_at": next_time.isoformat(),
                              "selected": [symbol for _, symbol, _ in selected]})
        initial_benchmark = next((row["benchmark_price"] for row in curve if row["benchmark_price"]), None)
        final_benchmark = next((row["benchmark_price"] for row in reversed(curve) if row["benchmark_price"]), None)
        metrics = performance_metrics(curve, ledger.fills)
        return {"version": self.VERSION, "equity_curve": curve, "decisions": decisions,
                "fills": ledger.fills, "ending_equity": curve[-1]["equity"] if curve else config.starting_cash,
                "benchmark_return": (final_benchmark / initial_benchmark - 1) if initial_benchmark and final_benchmark else None,
                "performance": metrics,
                "manifest": ledger.manifest()}
