from __future__ import annotations

from dataclasses import dataclass
import math

from .models import DecisionLabel


@dataclass(frozen=True)
class PredictionOutcome:
    actual_return: float
    direction_correct: bool
    brier_score: float
    magnitude_error: float


def evaluate_directional_prediction(label: str, confidence: float, baseline_price: float,
                                    outcome_price: float, expected_low: float,
                                    expected_high: float) -> PredictionOutcome:
    """Score one directional forecast once its exact horizon price is available."""
    decision = DecisionLabel(label)
    if decision is DecisionLabel.NO_ACTION:
        raise ValueError("NO_ACTION predictions do not assert a direction")
    if not 0 <= confidence <= 1:
        raise ValueError("confidence must be between zero and one")
    if baseline_price <= 0 or outcome_price <= 0:
        raise ValueError("evaluation prices must be positive")
    if expected_low < 0 or expected_high < expected_low:
        raise ValueError("expected magnitude range is invalid")

    actual_return = outcome_price / baseline_price - 1
    signed_return = actual_return if decision is DecisionLabel.LONG_CANDIDATE else -actual_return
    direction_correct = signed_return > 0
    magnitude = abs(actual_return)
    if magnitude < expected_low:
        magnitude_error = expected_low - magnitude
    elif magnitude > expected_high:
        magnitude_error = magnitude - expected_high
    else:
        magnitude_error = 0.0
    return PredictionOutcome(
        actual_return=actual_return,
        direction_correct=direction_correct,
        brier_score=(confidence - float(direction_correct)) ** 2,
        magnitude_error=magnitude_error,
    )


def evaluate_relative_return(label: str, baseline: float, outcome: float,
                             benchmark_baseline: float, benchmark_outcome: float,
                             round_trip_cost_bps: float = 10,
                             materiality_bps: float = 5) -> dict:
    """Paired-price research score; callers must align observation timestamps.

    Short scores compare a short security with a short benchmark. This is an
    event study, not a cash-account return or an estimate of statistical alpha.
    """
    decision = DecisionLabel(label)
    if decision is DecisionLabel.NO_ACTION:
        raise ValueError("NO_ACTION has no directional return")
    prices = (baseline, outcome, benchmark_baseline, benchmark_outcome)
    if any(not math.isfinite(p) or p <= 0 for p in prices):
        raise ValueError("prices must be finite and positive")
    if any(not math.isfinite(v) or v < 0 for v in (round_trip_cost_bps, materiality_bps)):
        raise ValueError("cost and materiality must be finite and nonnegative")
    direction = 1 if decision is DecisionLabel.LONG_CANDIDATE else -1
    raw = outcome / baseline - 1
    benchmark = benchmark_outcome / benchmark_baseline - 1
    net_excess = direction * (raw - benchmark) - round_trip_cost_bps / 10000
    band = materiality_bps / 10000
    return {"actual_return": raw, "benchmark_return": benchmark,
            "net_excess_return": net_excess,
            "result": "outperform" if net_excess > band else
                      "underperform" if net_excess < -band else "neutral"}
