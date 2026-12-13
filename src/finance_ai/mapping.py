from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from .models import Exposure


@dataclass(frozen=True)
class MappingRule:
    category: str
    keywords: tuple[str, ...]
    symbols: tuple[str, ...]
    rationale: str
    base_impact: float = 20.0
    expected_abs_move_low: float = 0.0
    expected_abs_move_high: float = 0.003
    horizon_seconds: int = 3600


class DeterministicMapper:
    def __init__(self, rules: list[MappingRule]) -> None:
        self.rules = tuple(rules)

    @classmethod
    def from_json(cls, path: Path) -> "DeterministicMapper":
        payload = json.loads(path.read_text(encoding="utf-8"))
        rules = [
            MappingRule(
                category=item["category"],
                keywords=tuple(k.lower() for k in item["keywords"]),
                symbols=tuple(s.upper() for s in item["symbols"]),
                rationale=item["rationale"],
                base_impact=float(item.get("base_impact", 20)),
                expected_abs_move_low=float(item.get("expected_abs_move_low", 0)),
                expected_abs_move_high=float(item.get("expected_abs_move_high", 0.003)),
                horizon_seconds=int(item.get("horizon_seconds", 3600)),
            )
            for item in payload
        ]
        return cls(rules)

    def map(self, title: str, summary: str) -> tuple[Exposure, ...]:
        text = f"{title}\n{summary}".lower()
        found: dict[tuple[str, str], Exposure] = {}
        for rule in self.rules:
            if any(keyword in text for keyword in rule.keywords):
                for symbol in rule.symbols:
                    exposure = Exposure(rule.category, symbol, rule.rationale)
                    found[(rule.category, symbol)] = exposure
        return tuple(found[key] for key in sorted(found))

    def matching_rules(self, title: str, summary: str) -> tuple[MappingRule, ...]:
        text = f"{title}\n{summary}".lower()
        return tuple(rule for rule in self.rules if any(keyword in text for keyword in rule.keywords))

