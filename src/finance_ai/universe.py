from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .timeutils import ensure_utc


@dataclass(frozen=True)
class UniverseMember:
    symbol: str
    effective_from: datetime
    effective_to: datetime | None
    asset_type: str
    sector: str
    source_url: str
    source_name: str

    def __post_init__(self) -> None:
        ensure_utc(self.effective_from)
        if self.effective_to:
            ensure_utc(self.effective_to)
            if self.effective_to < self.effective_from:
                raise ValueError("universe membership ends before it begins")
        if not self.source_url.startswith("https://"):
            raise ValueError("universe membership requires an HTTPS provenance URL")


class ResearchUniverse:
    """Point-in-time universe. Absence of a dated record never implies membership."""

    def __init__(self, members: list[UniverseMember] | tuple[UniverseMember, ...]):
        self.members = tuple(members)

    def symbols_at(self, as_of: datetime, asset_types: set[str] | None = None) -> set[str]:
        ensure_utc(as_of)
        return {
            member.symbol.upper() for member in self.members
            if member.effective_from <= as_of
            and (member.effective_to is None or as_of <= member.effective_to)
            and (not asset_types or member.asset_type in asset_types)
        }

    def require_membership(self, symbol: str, as_of: datetime) -> None:
        if symbol.upper() not in self.symbols_at(as_of):
            raise ValueError(f"{symbol.upper()} was not in the sourced universe at the decision timestamp")
