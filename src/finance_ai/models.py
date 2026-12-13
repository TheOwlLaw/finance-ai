from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from .timeutils import ensure_utc


class SourceAuthority(str, Enum):
    PRIMARY_OFFICIAL = "primary_official"
    OFFICIAL_AGGREGATE = "official_aggregate"
    SECONDARY_NEWS = "secondary_news"


class DecisionLabel(str, Enum):
    LONG_CANDIDATE = "LONG_CANDIDATE"
    SHORT_CANDIDATE = "SHORT_CANDIDATE"
    NO_ACTION = "NO_ACTION"


class EventTiming(str, Enum):
    SCHEDULED = "scheduled"
    UNSCHEDULED = "unscheduled"
    UNKNOWN = "unknown"


class IntentSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class IntentStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELED = "canceled"
    ERROR = "error"


@dataclass(frozen=True)
class ResearchThesis:
    label: DecisionLabel
    symbol: str | None
    category: str | None
    confidence: float
    horizon_seconds: int
    expires_at: datetime
    causal_mechanism: str
    evidence: tuple[str, ...]
    counterarguments: tuple[str, ...]
    gate_reasons: tuple[str, ...]
    classifier_version: str
    prompt_version: str
    signal_type: str = "unclassified"
    direction: str = "uncertain"
    relationship_type: str | None = None
    expected_move_low: float | None = None
    expected_move_high: float | None = None
    remaining_move_score: float | None = None

    def __post_init__(self) -> None:
        ensure_utc(self.expires_at)
        if not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between zero and one")
        if self.label is not DecisionLabel.NO_ACTION and not self.symbol:
            raise ValueError("candidate theses require a symbol")
        if self.horizon_seconds <= 0:
            raise ValueError("horizon_seconds must be positive")
        if self.expected_move_low is not None and self.expected_move_low < 0:
            raise ValueError("expected_move_low cannot be negative")
        if self.expected_move_high is not None and (self.expected_move_high < 0 or
                                                     (self.expected_move_low is not None and
                                                      self.expected_move_high < self.expected_move_low)):
            raise ValueError("expected move range is invalid")
        if self.remaining_move_score is not None and not 0 <= self.remaining_move_score <= 1:
            raise ValueError("remaining_move_score must be between zero and one")


@dataclass(frozen=True)
class SourceRecord:
    provider: str
    external_id: str
    canonical_url: str
    title: str
    summary: str
    published_at: datetime | None
    provider_time: datetime | None
    retrieved_at: datetime
    raw_content: bytes = field(repr=False)
    authority: SourceAuthority = SourceAuthority.PRIMARY_OFFICIAL
    category: str = "other_official"
    timing: EventTiming = EventTiming.UNSCHEDULED
    expected_release_at: datetime | None = None
    update_of_external_id: str | None = None
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        ensure_utc(self.retrieved_at)
        if self.published_at:
            ensure_utc(self.published_at)
        if self.provider_time:
            ensure_utc(self.provider_time)
        if self.expected_release_at:
            ensure_utc(self.expected_release_at)
        if not self.external_id.strip() or not self.title.strip():
            raise ValueError("Source records require an external_id and title")


@dataclass(frozen=True)
class Exposure:
    category: str
    symbol: str
    rationale: str


@dataclass(frozen=True)
class Event:
    fingerprint: str
    provider: str
    external_id: str
    canonical_url: str
    title: str
    summary: str
    published_at: datetime | None
    provider_time: datetime | None
    retrieved_at: datetime
    analysis_started_at: datetime
    analysis_completed_at: datetime
    content_hash: str
    authority: SourceAuthority
    exposures: tuple[Exposure, ...] = ()
    category: str = "other_official"
    timing: EventTiming = EventTiming.UNSCHEDULED
    expected_release_at: datetime | None = None
    update_of_external_id: str | None = None
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        ensure_utc(self.retrieved_at)
        ensure_utc(self.analysis_started_at)
        ensure_utc(self.analysis_completed_at)
        if self.analysis_completed_at < self.analysis_started_at:
            raise ValueError("analysis_completed_at precedes analysis_started_at")
        if self.expected_release_at:
            ensure_utc(self.expected_release_at)


@dataclass(frozen=True)
class ScheduledRelease:
    provider: str
    external_id: str
    title: str
    category: str
    expected_release_at: datetime
    canonical_url: str
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        ensure_utc(self.expected_release_at)
        if not self.external_id.strip() or not self.title.strip():
            raise ValueError("Scheduled releases require an external_id and title")


@dataclass(frozen=True)
class OrderIntent:
    idempotency_key: str
    thesis_id: int
    symbol: str
    side: IntentSide
    notional: float
    created_at: datetime
    expires_at: datetime
    status: IntentStatus = IntentStatus.DRAFT
    intent_kind: str = "entry"
    parent_position_id: int | None = None

    def __post_init__(self) -> None:
        ensure_utc(self.created_at)
        ensure_utc(self.expires_at)
        if self.notional <= 0:
            raise ValueError("order intent notional must be positive")
        if self.expires_at <= self.created_at:
            raise ValueError("order intent must expire after creation")
        if self.intent_kind not in {"entry", "exit"}:
            raise ValueError("intent_kind must be entry or exit")
