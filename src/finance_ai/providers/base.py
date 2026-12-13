from __future__ import annotations

from typing import Protocol

from ..models import ScheduledRelease, SourceRecord


class EventSource(Protocol):
    name: str
    polling_seconds: int
    metadata: dict

    def fetch(self) -> list[SourceRecord]: ...

    def fetch_schedule(self) -> list[ScheduledRelease]: ...

    def cursor(self, records: list[SourceRecord]) -> str | None: ...


class MarketDataProvider(Protocol):
    name: str

    def latest_trade(self, symbol: str) -> tuple[float, object]: ...

    def latest_quote(self, symbol: str) -> tuple[float, float, object]: ...
