from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import math
import re
from statistics import median

from .timeutils import ensure_utc


class SignalType(str, Enum):
    DIRECT = "direct_event"
    CAUSAL = "causal_read_through"
    MACRO = "macro_factor"


REJECTION_STAGES = (
    ("safety", ("prompt-injection", "canonical https", "identifier is invalid")),
    ("freshness", ("stale",)),
    ("importance", ("impact score",)),
    ("mapping", ("security exposure", "mapped symbol", "allowlist")),
    ("evidence", ("confirmed action", "tentative", "surprise", "evidence")),
    ("direction", ("direction", "ambiguous")),
    ("market_data", ("liquidity", "quote", "spread", "market data")),
    ("reaction", ("priced", "exhausted", "remaining edge")),
    ("risk", ("risk", "position", "notional", "cooldown", "order cap")),
)


def rejection_stage(reason: str) -> str:
    lowered = reason.lower()
    for stage, phrases in REJECTION_STAGES:
        if any(phrase in lowered for phrase in phrases):
            return stage
    return "classifier_uncertainty"


def signal_type_for(category: str | None, effect_type: str | None,
                    explicit_company: bool = False) -> SignalType:
    if explicit_company or effect_type == "direct" and category == "explicit_company_mention":
        return SignalType.DIRECT
    if effect_type in {"indirect", "second_order", "causal"}:
        return SignalType.CAUSAL
    if category in {
        "monetary_policy", "cpi", "ppi", "jobs", "jolts", "gdp", "pce",
        "trade_tariffs", "sanctions", "energy", "geopolitics", "currency",
    } or effect_type == "macro":
        return SignalType.MACRO
    return SignalType.CAUSAL if effect_type else SignalType.DIRECT


def propagate_confidence(confidences: list[float] | tuple[float, ...],
                         hop_penalty: float = 0.9) -> float:
    if not 0 < hop_penalty <= 1:
        raise ValueError("hop_penalty must be in (0, 1]")
    if not confidences:
        return 0.0
    value = 1.0
    for confidence in confidences:
        if not 0 <= confidence <= 1:
            raise ValueError("relationship confidence must be between zero and one")
        value *= confidence
    value *= hop_penalty ** max(0, len(confidences) - 1)
    return round(value, 6)


@dataclass(frozen=True)
class ReactionFeatures:
    initial_reaction_pct: float | None
    market_adjusted_reaction_pct: float | None
    abnormal_volume: float | None
    realized_volatility_change: float | None
    reaction_speed: float | None
    move_exhaustion_score: float | None
    remaining_move_score: float | None
    signal_decay: float
    expected_holding_period: int
    state: str


def reaction_features(reactions: list[dict] | tuple[dict, ...], expected_high: float,
                      age_seconds: float, horizon_seconds: int,
                      benchmark_reactions: list[dict] | tuple[dict, ...] = ()) -> ReactionFeatures:
    """Compute only features supported by captured point-in-time snapshots.

    Volume and realized-volatility values remain None until bar data is actually
    captured; the system must not manufacture them from last-trade snapshots.
    """
    measured = sorted(
        (row for row in reactions if int(row.get("horizon_seconds", -1)) > 0
         and row.get("return_from_detection") is not None),
        key=lambda row: int(row["horizon_seconds"]),
    )
    initial = float(measured[0]["return_from_detection"]) if measured else None
    latest = float(measured[-1]["return_from_detection"]) if measured else None
    benchmark_by_horizon = {
        int(row["horizon_seconds"]): float(row["return_from_detection"])
        for row in benchmark_reactions if row.get("return_from_detection") is not None
    }
    adjusted = None
    if measured:
        adjusted = latest - benchmark_by_horizon.get(int(measured[-1]["horizon_seconds"]), 0.0)
    speed = None
    if measured:
        seconds = max(1, int(measured[0]["horizon_seconds"]))
        speed = abs(initial or 0.0) / seconds
    exhaustion = None if latest is None else min(1.0, abs(latest) / max(expected_high, 1e-9))
    remaining = None if exhaustion is None else max(0.0, 1.0 - exhaustion)
    decay = math.exp(-max(0.0, age_seconds) / max(1, horizon_seconds))
    if not measured:
        state = "awaiting_reaction"
    elif exhaustion is not None and exhaustion >= 1:
        state = "exhausted"
    elif len(measured) > 1 and abs(float(measured[-1]["return_from_detection"])) < abs(float(measured[-2]["return_from_detection"])):
        state = "reversing"
    elif remaining is not None and remaining >= 0.5:
        state = "not_fully_reflected"
    else:
        state = "continuing"
    return ReactionFeatures(initial, adjusted, None, None, speed, exhaustion, remaining,
                            decay, horizon_seconds, state)


def forward_abnormal_return(entry_price: float, exit_price: float,
                            benchmark_entry: float | None = None,
                            benchmark_exit: float | None = None) -> float:
    if entry_price <= 0 or exit_price <= 0:
        raise ValueError("security prices must be positive")
    security_return = exit_price / entry_price - 1
    if benchmark_entry is None or benchmark_exit is None:
        return security_return
    if benchmark_entry <= 0 or benchmark_exit <= 0:
        raise ValueError("benchmark prices must be positive")
    return security_return - (benchmark_exit / benchmark_entry - 1)


def calibration_table(samples: list[dict], bin_width: float = 0.1) -> list[dict]:
    if not 0 < bin_width <= 1:
        raise ValueError("bin_width must be in (0, 1]")
    bins: dict[tuple[float, float], list[dict]] = {}
    for sample in samples:
        confidence = float(sample["confidence"])
        if not 0 <= confidence <= 1:
            raise ValueError("confidence must be between zero and one")
        lower = min(1 - bin_width, math.floor(confidence / bin_width) * bin_width)
        key = (round(lower, 6), round(min(1.0, lower + bin_width), 6))
        bins.setdefault(key, []).append(sample)
    result = []
    for (lower, upper), rows in sorted(bins.items()):
        returns = [float(row["abnormal_return"]) for row in rows]
        correct = [bool(row["direction_correct"]) for row in rows]
        downside = [value for value in returns if value < 0]
        result.append({
            "confidence_low": lower, "confidence_high": upper, "sample_size": len(rows),
            "directional_accuracy": sum(correct) / len(correct),
            "mean_abnormal_return": sum(returns) / len(returns),
            "median_abnormal_return": median(returns),
            "win_rate": sum(value > 0 for value in returns) / len(returns),
            "mean_downside": sum(downside) / len(downside) if downside else 0.0,
            "calibrated": len(rows) >= 30,
        })
    return result


def normalized_reason(reason: str) -> str:
    lowered = reason.lower()
    lowered = re.sub(r"\d+(?:\.\d+)?", "#", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def require_point_in_time(decision_at: datetime, *available_at: datetime) -> None:
    ensure_utc(decision_at)
    for timestamp in available_at:
        ensure_utc(timestamp)
        if timestamp > decision_at:
            raise ValueError("future-poison evidence is unavailable at the decision timestamp")
