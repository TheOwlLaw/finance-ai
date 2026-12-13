from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math

from .backtest import AsOfContext


class FeatureRegistry:
    weights = {
        "revenue_growth": 0.09, "eps_growth": 0.06, "free_cash_flow_growth": 0.07,
        "growth_consistency": 0.04, "gross_margin": 0.06, "operating_margin": 0.08,
        "net_margin": 0.06, "return_on_equity": 0.06, "asset_turnover": 0.03,
        "free_cash_flow_margin": 0.08, "free_cash_flow_conversion": 0.05,
        "accruals_ratio": -0.04, "current_ratio": 0.04, "net_debt_to_revenue": -0.06,
        "capex_intensity": -0.02, "stock_compensation_to_revenue": -0.03,
        "share_dilution": -0.04, "pe_ratio": -0.04, "forward_pe": -0.03,
        "ev_to_ebitda": -0.04, "ev_to_fcf": -0.04, "price_to_sales": -0.03,
        "fcf_yield": 0.06, "earnings_yield": 0.05, "momentum_12m": 0.05,
        "volatility": -0.05, "beta": -0.02, "max_drawdown": -0.05,
        "earnings_variability": -0.04,
    }
    allowed = frozenset(weights)

    def validate(self, fact: "PointInTimeFact") -> None:
        if fact.metric not in self.allowed:
            raise ValueError(f"unregistered feature: {fact.metric}")
        if not math.isfinite(fact.value):
            raise ValueError("feature values must be finite")


@dataclass(frozen=True)
class PortfolioConstraints:
    method: str = "score_weighted"
    max_weight: float = 0.15
    sector_cap: float = 0.35
    minimum_weight: float = 0.01
    cash_weight: float = 0.05
    max_turnover: float = 1.0
    correlation_penalty: float = 0.35


@dataclass(frozen=True)
class PointInTimeFact:
    symbol: str
    metric: str
    value: float
    period_end: datetime
    available_at: datetime
    accession: str


class LongTermResearch:
    VERSION = "long-term-v2"

    def __init__(self, registry: FeatureRegistry | None = None):
        self.registry = registry or FeatureRegistry()

    def rank(self, context: AsOfContext, facts: list[PointInTimeFact],
             intelligence_signals: list[dict] | None = None,
             eligible_symbols: set[str] | None = None) -> list[dict]:
        latest: dict[tuple[str, str], PointInTimeFact] = {}
        for fact in facts:
            if eligible_symbols is not None and fact.symbol.upper() not in eligible_symbols:
                continue
            self.registry.validate(fact)
            context.require_available(fact.available_at)
            key = (fact.symbol.upper(), fact.metric)
            if key not in latest or (fact.period_end, fact.available_at) > (latest[key].period_end, latest[key].available_at):
                latest[key] = fact
        percentiles: dict[tuple[str, str], float] = {}
        for metric in self.registry.allowed:
            ordered = sorted((fact.value, symbol) for (symbol, name), fact in latest.items() if name == metric)
            for index, (_, symbol) in enumerate(ordered):
                percentiles[(symbol, metric)] = index / max(1, len(ordered) - 1) if len(ordered) > 1 else 0.5
        adjustments: dict[str, float] = {}
        mechanisms: dict[str, list[str]] = {}
        for signal in intelligence_signals or []:
            sign = 1 if signal["direction"] == "positive" else -1 if signal["direction"] == "negative" else 0
            reliability = 1.0 if signal["effect_type"] == "direct" else 0.5
            symbol = signal["symbol"]
            adjustments[symbol] = adjustments.get(symbol, 0.0) + sign * float(signal["confidence"]) * reliability
            mechanisms.setdefault(symbol, []).append(signal["mechanism"])
        results = []
        total_weight = sum(abs(weight) for weight in self.registry.weights.values())
        for symbol in sorted({key[0] for key in latest}):
            contributions, used_weight, raw = {}, 0.0, 0.0
            present = {metric for candidate, metric in latest if candidate == symbol}
            for metric in present:
                weight = self.registry.weights[metric]
                percentile = percentiles[(symbol, metric)]
                contribution = (percentile if weight > 0 else 1 - percentile) * abs(weight)
                contributions[metric] = contribution
                raw += contribution
                used_weight += abs(weight)
            fundamental = raw / used_weight if used_weight else 0.5
            adjustment = max(-0.05, min(0.05, adjustments.get(symbol, 0.0) * 0.02))
            rows = [fact for (candidate, _), fact in latest.items() if candidate == symbol]
            results.append({"symbol": symbol, "score": fundamental + adjustment,
                            "fundamental_score": fundamental, "feature_coverage": used_weight / total_weight,
                            "intelligence_adjustment": adjustment, "fact_count": len(rows),
                            "version": self.VERSION, "accessions": sorted({row.accession for row in rows}),
                            "feature_contributions": contributions,
                            "missing_features": sorted(self.registry.allowed - present),
                            "intelligence_mechanisms": sorted(set(mechanisms.get(symbol, [])))})
        return sorted(results, key=lambda row: (-row["score"], -row["feature_coverage"], row["symbol"]))

    def construct_portfolio(self, rankings: list[dict], count: int = 10, max_weight: float = 0.15,
                            constraints: PortfolioConstraints | None = None,
                            volatility: dict[str, float] | None = None,
                            sectors: dict[str, str] | None = None) -> list[dict]:
        if count <= 0 or not 0 < max_weight <= 1:
            raise ValueError("invalid portfolio constraints")
        policy = constraints or PortfolioConstraints(max_weight=max_weight)
        if policy.method not in {"equal", "score_weighted", "volatility_adjusted"}:
            raise ValueError("unknown portfolio weighting method")
        if not 0 <= policy.cash_weight < 1 or not 0 < policy.sector_cap <= 1:
            raise ValueError("invalid portfolio constraints")
        selected = rankings[:count]
        if not selected:
            return []
        volatility, sectors = volatility or {}, sectors or {}
        floor = min(float(row["score"]) for row in selected)
        raw = {}
        for row in selected:
            value = 1.0 if policy.method == "equal" else max(0.01, float(row["score"]) - floor + 0.01)
            if policy.method == "volatility_adjusted":
                value /= max(0.01, volatility.get(row["symbol"], 0.25))
            raw[row["symbol"]] = value
        investable = 1 - policy.cash_weight
        total = sum(raw.values())
        weights = {symbol: min(policy.max_weight, investable * value / total) for symbol, value in raw.items()}
        # Sector caps are enforced conservatively; unused capacity remains cash.
        for sector in set(sectors.get(symbol, "Unknown") for symbol in weights):
            members = [symbol for symbol in weights if sectors.get(symbol, "Unknown") == sector]
            sector_total = sum(weights[symbol] for symbol in members)
            if sector_total > policy.sector_cap:
                factor = policy.sector_cap / sector_total
                for symbol in members:
                    weights[symbol] *= factor
        by_symbol = {row["symbol"]: row for row in selected}
        return [{"symbol": symbol, "target_weight": weight, "score": by_symbol[symbol]["score"],
                 "sector": sectors.get(symbol, "Unknown"), "weighting_method": policy.method,
                 "strategy_book": "long_term"} for symbol, weight in
                sorted(weights.items(), key=lambda item: (-item[1], item[0])) if weight >= policy.minimum_weight]


class LongTermMonitor:
    def __init__(self, database, minimum_score: float = 0):
        self.database = database
        self.minimum_score = minimum_score

    def review(self, context: AsOfContext) -> dict:
        research = LongTermResearch()
        rankings = research.rank(context, self.database.long_term_facts_as_of(context.decision_at),
                                 self.database.stock_intelligence_signals_as_of(context.decision_at))
        invalidated = 0
        for row in self.database.dashboard_rows()["long_term_recommendations"]:
            if row["status"] != "active":
                continue
            latest = next((item for item in rankings if item["symbol"] == row["symbol"]), None)
            if latest is None or latest["score"] <= self.minimum_score:
                invalidated += self.database.invalidate_long_term_thesis(
                    row["symbol"], "latest point-in-time evidence no longer meets the score threshold",
                    context.decision_at,
                )
        return {"reviewed": len(rankings), "invalidated": invalidated}
