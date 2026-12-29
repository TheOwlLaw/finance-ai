from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re

from .analytics import propagate_confidence
from .models import Event, Exposure
from .mapping import disputed_export_action


def retail_import_increase(text: str) -> bool:
    """Require a US action and broad or Walmart-specific scope in one clause."""
    if "?" in text.split("\n", 1)[0]:
        return False
    normalized = re.sub(r"\bu\.s\.(?=\s|$)", "us", text.casefold())
    for clause in re.split(r"[.!?;\n]", normalized):
        if re.search(r"\b(?:if|unless|could|would|may|proposal|proposed|not|never|"
                     r"excluding|exempt|exempts?|exemptions?|excludes?|except|delays?|pauses?)\b", clause):
            continue
        action = re.search(
            r"\b(?:us|united states|white house|trump) (?:has |just )?"
            r"(?:imposes?|imposed|raises?|raised|increases?|increased|implements?|implemented) "
            r"(?:(?:a|an|new|additional|universal|blanket|broad|across-the-board|"
            r"\d+(?:%| percent)) ){0,5}(?:import )?(?:tariffs?|duties|duty)\b", clause)
        if not action:
            continue
        scope = clause[action.end():].strip()
        if re.match(r"on (?:walmart\b|(?:all|most) (?:imports|imported goods)\b(?! of\b| containing\b))", scope):
            return True
        if (re.search(r"\b(?:universal|blanket|across-the-board)\b", action.group())
                and (not scope or scope.startswith(("effective ", "starting ", "- ")))):
            return True
    return False


@dataclass(frozen=True)
class AssetProfile:
    symbol: str
    name: str
    asset_type: str = "equity"
    exchange: str = ""
    sector: str = ""
    industry: str = ""
    cik: str | None = None
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class AssetFact:
    symbol: str
    fact_type: str
    value: str
    source_url: str
    available_at: datetime
    confidence: float
    expires_at: datetime | None = None


@dataclass(frozen=True)
class AssetRelationship:
    source_symbol: str
    target: str
    relationship_type: str
    direction: str
    evidence_url: str
    confidence: float
    valid_from: datetime
    valid_to: datetime | None = None


@dataclass(frozen=True)
class MechanismRule:
    mechanism: str
    keywords: tuple[str, ...]
    target_type: str
    target: str
    direction: str
    effect_type: str
    rationale: str
    confidence: float
    horizon_seconds: int


@dataclass(frozen=True)
class StockImpact:
    symbol: str
    mechanism: str
    direction: str
    effect_type: str
    confidence: float
    horizon_seconds: int
    causal_chain: str
    evidence: tuple[str, ...]
    discovery_path: str


class CompanyAssetIntelligence:
    """Deterministic, point-in-time candidate discovery over a sourced asset graph."""

    VERSION = "company-asset-intelligence-v4"

    def __init__(self, assets: tuple[AssetProfile, ...], relationships: tuple[AssetRelationship, ...],
                 rules: tuple[MechanismRule, ...]) -> None:
        self.assets = {asset.symbol.upper(): asset for asset in assets}
        self.alias_patterns = {
            symbol: re.compile(r"(?<!\w)(?:" + "|".join(re.escape(alias) for alias in asset.aliases) + r")(?!\w)")
            for symbol, asset in self.assets.items() if asset.aliases
        }
        self.relationships = relationships
        self.rules = rules

    @classmethod
    def from_json(cls, path: Path) -> "CompanyAssetIntelligence":
        payload = json.loads(path.read_text(encoding="utf-8"))
        assets = tuple(AssetProfile(**{**row, "aliases": tuple(row.get("aliases", ()))})
                       for row in payload.get("assets", []))
        relationships = tuple(AssetRelationship(
            source_symbol=row["source_symbol"].upper(), target=row["target"].lower(),
            relationship_type=row["relationship_type"], direction=row.get("direction", "mixed"),
            evidence_url=row["evidence_url"], confidence=float(row["confidence"]),
            valid_from=datetime.fromisoformat(row["valid_from"].replace("Z", "+00:00")),
            valid_to=datetime.fromisoformat(row["valid_to"].replace("Z", "+00:00")) if row.get("valid_to") else None,
        ) for row in payload.get("relationships", []))
        rules = tuple(MechanismRule(
            mechanism=row["mechanism"], keywords=tuple(word.lower() for word in row["keywords"]),
            target_type=row["target_type"], target=row["target"].lower(), direction=row["direction"],
            effect_type=row["effect_type"], rationale=row["rationale"], confidence=float(row["confidence"]),
            horizon_seconds=int(row["horizon_seconds"]),
        ) for row in payload.get("mechanism_rules", []))
        return cls(assets, relationships, rules)

    def with_sec_company_directory(self, path: Path) -> "CompanyAssetIntelligence":
        if not path.exists():
            return self
        payload = json.loads(path.read_text(encoding="utf-8"))
        assets = dict(self.assets)
        primary_rows: dict[str, dict] = {}
        for row in payload.values():
            symbol = str(row.get("ticker") or "").upper()
            name = str(row.get("title") or "").strip()
            cik = str(row.get("cik_str") or "")
            if not symbol or not name or not re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", symbol):
                continue
            issuer_key = cik or name.lower()
            existing = primary_rows.get(issuer_key)
            # SEC's file includes preferred and other listed classes. Keep one
            # deterministic primary symbol per issuer for name-based discovery;
            # explicitly configured share classes remain available in self.assets.
            if existing is None or (len(symbol), symbol) < (len(existing["ticker"]), existing["ticker"]):
                primary_rows[issuer_key] = {"ticker": symbol, "title": name, "cik_str": cik}
        for row in primary_rows.values():
            symbol, name = row["ticker"], row["title"]
            assets.setdefault(symbol, AssetProfile(symbol, name, cik=row["cik_str"]))
        return CompanyAssetIntelligence(tuple(assets.values()), self.relationships, self.rules)

    def analyze(self, title: str, summary: str, as_of: datetime) -> tuple[StockImpact, ...]:
        original_text = f"{title}\n{summary}"
        text = original_text.lower()
        found: dict[tuple[str, str, str], StockImpact] = {}
        for asset in self.assets.values():
            name = asset.name.lower()
            ticker_hit = f"${asset.symbol.lower()}" in text
            name_hit = len(name) >= 5 and name in text
            alias_pattern = self.alias_patterns.get(asset.symbol.upper())
            alias_hit = alias_pattern.search(original_text) if alias_pattern else None
            if ticker_hit or name_hit or alias_hit:
                found[(asset.symbol, "explicit_company_mention", "direct")] = StockImpact(
                    asset.symbol, "explicit_company_mention", "mixed", "direct", 0.65, 3600,
                    f"The source explicitly names {asset.name} ({asset.symbol}); direction requires event analysis.",
                    ("https://www.sec.gov/files/company_tickers.json",), "explicit_name/sec_company_directory",
                )
        explicit_symbols = {impact.symbol for impact in found.values() if impact.mechanism == "explicit_company_mention"}
        for impact in self.traverse_company_graph(explicit_symbols, as_of):
            found[(impact.symbol, impact.mechanism, impact.effect_type)] = impact
        for rule in self.rules:
            if rule.mechanism == "tariff_import_cost":
                if not retail_import_increase(original_text):
                    continue
            elif not any(keyword in text for keyword in rule.keywords):
                continue
            for relation in self.relationships:
                if relation.relationship_type != rule.target_type or relation.target != rule.target:
                    continue
                if relation.valid_from > as_of or (relation.valid_to and relation.valid_to < as_of):
                    continue
                asset = self.assets.get(relation.source_symbol)
                if not asset:
                    continue
                confidence = round(min(rule.confidence, relation.confidence), 4)
                direction = self._combine_direction(rule.direction, relation.direction)
                chain = f"{rule.mechanism} → {relation.relationship_type}:{relation.target} → {asset.name} ({asset.symbol}) → {rule.rationale}"
                if rule.mechanism == "semiconductor_export_restriction" and disputed_export_action(text):
                    direction = "mixed"
                    chain = f"{asset.name} ({asset.symbol}) has chip exposure. Enactment is disputed."
                impact = StockImpact(asset.symbol, rule.mechanism, direction, rule.effect_type, confidence,
                                    rule.horizon_seconds, chain, (relation.evidence_url,),
                                    f"{rule.mechanism}/{relation.relationship_type}/{relation.target}")
                found[(impact.symbol, impact.mechanism, impact.effect_type)] = impact
        return tuple(sorted(found.values(), key=lambda item: (-item.confidence, item.symbol, item.mechanism)))

    def traverse_company_graph(self, seed_symbols: set[str], as_of: datetime, max_hops: int = 2,
                               min_confidence: float = 0.50,
                               seed_directions: dict[str, str] | None = None) -> tuple[StockImpact, ...]:
        """Traverse only sourced company-to-company edges with decaying confidence.

        Factor relationships continue to be handled by mechanism rules. A target is
        considered a company edge only when it resolves to the security master.
        """
        if max_hops < 1 or max_hops > 4:
            raise ValueError("max_hops must be between one and four")
        edges: dict[str, list[AssetRelationship]] = {}
        for relationship in self.relationships:
            target_symbol = relationship.target.upper()
            if target_symbol not in self.assets:
                continue
            if relationship.valid_from > as_of or (relationship.valid_to and relationship.valid_to < as_of):
                continue
            edges.setdefault(relationship.source_symbol.upper(), []).append(relationship)
        results: dict[tuple[str, str], StockImpact] = {}
        seed_directions = {key.upper(): value for key, value in (seed_directions or {}).items()}
        frontier = [(symbol.upper(), (symbol.upper(),), (), (), seed_directions.get(symbol.upper(), "mixed"))
                    for symbol in seed_symbols]
        for hop in range(1, max_hops + 1):
            following = []
            for current, path, confidences, evidence, parent_direction in frontier:
                for relation in edges.get(current, []):
                    target = relation.target.upper()
                    if target in path:
                        continue
                    propagated = propagate_confidence((*confidences, relation.confidence))
                    if propagated < min_confidence:
                        continue
                    if parent_direction not in {"positive", "negative"}:
                        direction = "mixed"
                    elif relation.direction == "inverse":
                        direction = "negative" if parent_direction == "positive" else "positive"
                    elif relation.direction in {"direct", "positive"}:
                        direction = parent_direction
                    else:
                        direction = "mixed"
                    chain = " → ".join((*path, f"{relation.relationship_type}:{target}"))
                    mechanism = f"company_{relation.relationship_type}"
                    candidate = StockImpact(
                        target, mechanism, direction, "causal", propagated,
                        max(3600, 3600 * hop), chain, (*evidence, relation.evidence_url),
                        f"company_graph/{hop}_hop/{relation.relationship_type}",
                    )
                    key = (target, mechanism)
                    if key not in results or results[key].confidence < candidate.confidence:
                        results[key] = candidate
                    following.append((target, (*path, target), (*confidences, relation.confidence),
                                      (*evidence, relation.evidence_url), direction))
            frontier = following
        return tuple(sorted(results.values(), key=lambda item: (-item.confidence, item.symbol)))

    def enrich_event(self, event: Event) -> tuple[Event, tuple[StockImpact, ...]]:
        # Relationships must have been public by the observation cutoff. Using wall-clock
        # analysis time would leak later graph updates into historical ingestion/replay.
        as_of = event.retrieved_at
        impacts = self.analyze(event.title, event.summary, as_of)
        existing = {(item.category, item.symbol): item for item in event.exposures}
        for impact in impacts:
            existing[(impact.mechanism, impact.symbol)] = Exposure(
                impact.mechanism, impact.symbol, impact.causal_chain
            )
        from dataclasses import replace
        return replace(event, exposures=tuple(existing[key] for key in sorted(existing))), impacts

    @staticmethod
    def _combine_direction(event_direction: str, relationship_direction: str) -> str:
        if "uncertain" in {event_direction, relationship_direction} or "mixed" in {event_direction, relationship_direction}:
            return "mixed"
        if relationship_direction == "inverse":
            return "negative" if event_direction == "positive" else "positive"
        return event_direction
