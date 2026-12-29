from __future__ import annotations

from dataclasses import dataclass
import json
import re
from pathlib import Path

from .models import Exposure


def disputed_export_action(text: str) -> bool:
    """A refusal to enact a restriction is not a new restriction or guaranteed relief."""
    text = " ".join(text.casefold().replace("\u2019", "'").split())
    return bool(re.search(r"\bexport (?:controls?|restrictions?|bans?)\b", text)
                and re.search(r"\b(?:(?:won't|will not|would not|refus(?:e|es|ed) to|declin(?:e|es|ed) to) "
                              r"(?:sign|enact|approve|implement|impose)|veto(?:es|ed|ing)?|"
                              r"not (?:yet )?signed|unsigned)\b", text))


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


_COURT_PENALTY = re.compile(
    r"\b(?:motion for sanctions|rule 11 sanctions|discovery sanctions|"
    r"(?:attorney|lawyer|counsel)s? (?:faces?|risks?|hit with|ordered to pay) sanctions|"
    r"(?:judge|court) (?:weighs|threatens|imposes) sanctions (?:against|on) (?:a |an )?(?:lawyer|attorney)s?|"
    r"sanctions (?:for|over) (?:citing|filing|judge.shopping)|ai.related sanctions)\b"
)
_ECONOMIC = re.compile(
    r"\b(?:ofac|specially designated nationals|treasury|sanctions against (?:russia|iran|china)|embargo|asset freeze|export controls?|"
    r"(?:economic|financial|trade|international|secondary|u\.?s\.?|eu|uk|iranian|russian) sanctions)\b"
)


_UTILITY_RATE = re.compile(
    r"\b(?:(?:electricity|utility|telecom|water|edam|large[- ]load|feed[- ]in)\s+tariffs?"
    r"|utility commission\b[^.!?;\n]{0,40}\btariffs? on data centers?)\b", re.I
)
_CROSS_BORDER = re.compile(
    r"\b(?:imports?|exports?|customs|cross[- ]border|trade agreement|trade restriction|"
    r"import dut(?:y|ies)|imported|exported)\b", re.I
)


def trade_context(text):
    """Remove utility rate phrases while preserving explicit trade context."""
    if "tariff" not in text.lower() or _CROSS_BORDER.search(text):
        return text
    return _UTILITY_RATE.sub(" ", text)


def matches(rule, text):
    if rule.category == 'trade_tariffs':
        text = trade_context(text)
    if not any(keyword in text for keyword in rule.keywords):
        return False
    if rule.category == "sanctions" and _COURT_PENALTY.search(text):
        return bool(_ECONOMIC.search(text))
    return True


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
        found: dict[tuple[str, str], Exposure] = {}
        for rule in self.matching_rules(title, summary):
            for symbol in rule.symbols:
                exposure = Exposure(rule.category, symbol, rule.rationale)
                found[(rule.category, symbol)] = exposure
        return tuple(found[key] for key in sorted(found))

    def matching_rules(self, title: str, summary: str) -> tuple[MappingRule, ...]:
        text = f"{title}\n{summary}".lower()
        return tuple(rule for rule in self.rules if matches(rule, text))

