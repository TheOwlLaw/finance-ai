from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
import re

from .mapping import MappingRule
from .models import Event


ACTION_WORDS = {
    "approved", "decision", "effective", "emergency", "immediately",
    "implements", "raises", "reduces", "sanctions", "suspends", "unexpected",
}
TENTATIVE_WORDS = {"considering", "could", "draft", "may", "proposal", "proposed", "seeks comment"}
ADMINISTRATIVE_PHRASES = {
    "employee", "leadership", "meeting minutes", "membership", "personnel",
    "task force", "termination of enforcement action",
}
STOP_WORDS = {
    "a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "the", "to", "with",
    "board", "federal", "release", "statement", "announces", "sec",
}


@dataclass(frozen=True)
class ImpactEstimate:
    score: float
    band: str
    direction: str
    expected_abs_move_low: float
    expected_abs_move_high: float
    horizon_seconds: int
    confidence: float
    method_version: str
    factors: dict[str, float | str]
    rationale: str


def title_tokens(title: str) -> set[str]:
    return {
        token for token in re.findall(r"[a-z0-9]+", title.lower())
        if len(token) > 2 and token not in STOP_WORDS
    }


def title_similarity(left: str, right: str) -> float:
    a, b = title_tokens(left), title_tokens(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def impact_band(score: float) -> str:
    if score >= 80:
        return "Very high"
    if score >= 60:
        return "High"
    if score >= 40:
        return "Medium"
    if score >= 20:
        return "Low"
    return "Very low"


class DeterministicImpactEstimator:
    """Transparent Phase-1 prior, intended for later calibration against outcomes."""

    method_version = "heuristic-v2"

    def estimate(self, event: Event, rules: tuple[MappingRule, ...]) -> ImpactEstimate:
        text = f"{event.title} {event.summary}".lower()
        base = max((rule.base_impact for rule in rules), default=8.0)
        authority_bonus = 6.0 if event.authority.value == "primary_official" else 2.0
        action_hits = sum(1 for word in ACTION_WORDS if word in text)
        tentative_hits = sum(1 for word in TENTATIVE_WORDS if word in text)
        administrative_hits = sum(1 for phrase in ADMINISTRATIVE_PHRASES if phrase in text)
        action_adjustment = min(10.0, action_hits * 3.0) - min(12.0, tentative_hits * 4.0)
        administrative_penalty = min(45.0, administrative_hits * 18.0)
        breadth_bonus = min(6.0, math.log2(max(1, len({e.symbol for e in event.exposures}))) * 3.0)
        reference_time = event.published_at or event.provider_time
        latency_seconds = max(0.0, (event.retrieved_at - reference_time).total_seconds()) if reference_time else 0.0
        freshness_penalty = min(20.0, latency_seconds / 180.0)
        score = max(
            0.0,
            min(100.0, base + authority_bonus + action_adjustment + breadth_bonus - freshness_penalty - administrative_penalty),
        )

        low = min((rule.expected_abs_move_low for rule in rules), default=0.0)
        high = max((rule.expected_abs_move_high for rule in rules), default=0.002)
        range_scale = max(0.1, min(1.25, score / max(base, 1.0)))
        low *= range_scale
        high *= range_scale
        horizon = min((rule.horizon_seconds for rule in rules), default=3600)
        confidence = max(0.15, min(0.65, 0.28 + 0.04 * len(rules) + 0.03 * action_hits - 0.04 * tentative_hits))
        categories = sorted({rule.category for rule in rules})
        rationale = (
            "Transparent category prior adjusted for source authority, action/proposal language, "
            "exposure breadth, and detection latency. Direction is intentionally uncertain until "
            "surprise and security-specific exposure are analyzed."
        )
        return ImpactEstimate(
            score=round(score, 2),
            band=impact_band(score),
            direction="uncertain",
            expected_abs_move_low=round(low, 6),
            expected_abs_move_high=round(high, 6),
            horizon_seconds=horizon,
            confidence=round(confidence, 3),
            method_version=self.method_version,
            factors={
                "categories": ",".join(categories) or "unmapped",
                "base": base,
                "authority_bonus": authority_bonus,
                "action_adjustment": action_adjustment,
                "administrative_penalty": administrative_penalty,
                "breadth_bonus": round(breadth_bonus, 2),
                "freshness_penalty": round(freshness_penalty, 2),
                "publication_to_retrieval_seconds": round(latency_seconds, 3),
            },
            rationale=rationale,
        )
