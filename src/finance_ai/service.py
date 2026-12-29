from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import hashlib
import json
import time

from .impact import DeterministicImpactEstimator
from .intelligence import CompanyAssetIntelligence
from .mapping import DeterministicMapper
from .models import Event, EventTiming, Exposure, SourceAuthority, SourceRecord
from .providers.base import EventSource, MarketDataProvider
from .research import ConservativeEventClassifier, EventClassifier, ResearchPolicy, assess_market_reaction
from .storage import Database
from .timeutils import parse_timestamp, utc_now


# -1 is the system-detection baseline. Positive horizons are measured from the
# source publication/provider time and are never backfilled with a current quote.
REACTION_HORIZONS = (-1, 60, 300, 1800, 3600, 86400, 259200, 432000, 1728000)


def build_event(record: SourceRecord, mapper: DeterministicMapper) -> Event:
    analysis_start = utc_now()
    canonical = record.canonical_url.strip()
    fingerprint_input = f"{record.provider}\x1f{record.external_id}\x1f{canonical}".encode("utf-8")
    content_input = f"{record.title}\x1f{record.summary}\x1f{record.published_at}\x1f{record.provider_time}".encode("utf-8")
    event = Event(
        fingerprint=hashlib.sha256(fingerprint_input).hexdigest(),
        provider=record.provider,
        external_id=record.external_id,
        canonical_url=canonical,
        title=record.title,
        summary=record.summary,
        published_at=record.published_at,
        provider_time=record.provider_time,
        retrieved_at=record.retrieved_at,
        analysis_started_at=analysis_start,
        analysis_completed_at=utc_now(),
        content_hash=hashlib.sha256(content_input).hexdigest(),
        authority=record.authority,
        exposures=mapper.map(record.title, record.summary),
        category=record.category,
        timing=record.timing,
        expected_release_at=record.expected_release_at,
        update_of_external_id=record.update_of_external_id,
        source_metadata=record.source_metadata,
    )
    return event


class ObserverService:
    def __init__(self, database: Database, sources: list[EventSource], mapper: DeterministicMapper,
                 market_data: MarketDataProvider | None = None,
                 impact_estimator: DeterministicImpactEstimator | None = None,
                 classifier: EventClassifier | None = None,
                 research_policy: ResearchPolicy | None = None,
                 asset_intelligence: CompanyAssetIntelligence | None = None) -> None:
        self.database = database
        self.sources = sources
        self._schedule_refresh_at: dict[str, float] = {}
        self.mapper = mapper
        self.market_data = market_data
        self.impact_estimator = impact_estimator or DeterministicImpactEstimator()
        self.classifier = classifier or ConservativeEventClassifier()
        self.research_policy = research_policy or ResearchPolicy(require_liquidity=market_data is not None)
        self.asset_intelligence = asset_intelligence
        self.database.set_active_providers([source.name for source in sources])
        if self.asset_intelligence:
            self.database.seed_asset_intelligence(self.asset_intelligence, utc_now())

    def run_once(self, force: bool = True) -> dict[str, int]:
        with self.database.ingestion_session():
            return self._ingest(force)

    def _ingest(self, force: bool) -> dict[str, int]:
        totals = {"seen": 0, "created": 0, "versions": 0, "scheduled": 0, "theses": 0,
                  "reactions": 0, "stock_impacts": 0}
        scheduled_news = {s.name for s in self.sources
                          if not force and getattr(s,'source_type',None)=='news_aggregator'}
        selected = self.database.next_news_provider(scheduled_news,utc_now()) if scheduled_news else None
        for source in self.sources:
            started = utc_now()
            polling_seconds = int(getattr(source, "polling_seconds", 60))
            metadata = dict(getattr(source, "metadata", {}))
            self.database.register_provider(source.name, type(source).__name__, polling_seconds, metadata)
            if source.name in scheduled_news and source.name != selected:
                continue
            if not force and not self.database.provider_due(source.name, started):
                continue
            run_id = self.database.start_ingestion(source.name, started)
            search_kind = None
            seen = created = versions = 0
            try:
                schedule_error = None
                fetch_schedule = getattr(source, "fetch_schedule", None)
                if fetch_schedule and (force or time.monotonic() >= self._schedule_refresh_at.get(source.name, 0)):
                    try:
                        releases = list(fetch_schedule())
                        totals["scheduled"] += self.database.store_scheduled_releases(releases, utc_now())
                        # The database retains releases for matching on every headline poll.
                        if releases:
                            self._schedule_refresh_at[source.name] = time.monotonic() + 900
                    except Exception as exc:
                        schedule_error = f"schedule: {type(exc).__name__}: {exc}"
                try:
                    fetch_started = utc_now()
                    records = source.fetch()
                    fetched_at = utc_now()
                finally:
                    search_kind = getattr(source,'search_kind',None)
                for record in records:
                    seen += 1
                    matched = self.database.match_scheduled_release(
                        record.provider, record.category, record.title,
                        record.published_at or record.provider_time or record.retrieved_at,
                    )
                    if matched:
                        record = replace(
                            record, timing=EventTiming.SCHEDULED,
                            expected_release_at=parse_timestamp(matched["expected_release_at"]),
                            source_metadata={**record.source_metadata, "schedule_external_id": matched["external_id"]},
                        )
                    event = build_event(record, self.mapper)
                    stock_impacts = ()
                    if self.asset_intelligence:
                        event, stock_impacts = self.asset_intelligence.enrich_event(event)
                    rules = self.mapper.matching_rules(record.title, record.summary)
                    estimate = self.impact_estimator.estimate(event, rules)
                    # Keep the standard reaction series and observe the mapped impact horizon too.
                    horizons = REACTION_HORIZONS
                    if estimate.horizon_seconds > 0 and estimate.horizon_seconds not in horizons:
                        horizons = tuple(sorted((*horizons, estimate.horizon_seconds)))
                    event_id, is_created, is_version = self.database.store_record(record, event, horizons)
                    if is_version and stock_impacts:
                        totals["stock_impacts"] += self.database.store_stock_impacts(
                            event_id, self.database.event_version(event_id), stock_impacts,
                            event.analysis_completed_at, self.asset_intelligence.VERSION,
                        )
                    if is_version and self.asset_intelligence:
                        self.database.mark_intelligence_evaluated(
                            event_id, self.database.event_version(event_id), self.asset_intelligence.VERSION,
                            event.analysis_completed_at, len(stock_impacts),
                        )
                    self.database.store_impact_and_cluster(event_id, event, estimate, replace=is_version)
                    if is_version:
                        self.capture_liquidity(event_id, event)
                        totals["theses"] += self._classify(event_id, self.database.event_version(event_id), event, estimate.score)
                    created += int(is_created)
                    versions += int(is_version)
                # Resume can occur mid-request or after retrieval. Preserve the
                # evidence, but require a new poll after a full entry-window gap.
                processed_at = utc_now()
                interrupted = (not fetch_started <= fetched_at <= processed_at or
                               (processed_at - fetch_started).total_seconds() >= 600)
                if interrupted:
                    schedule_error = 'poll interrupted or clock changed' + (
                        f' | {schedule_error}' if schedule_error else '')
                status = "degraded" if schedule_error else "ok"
                self.database.finish_ingestion(run_id, status, seen, created, schedule_error, search_kind=search_kind)
                cursor = source.cursor(records) if hasattr(source, "cursor") else None
                self.database.mark_provider_poll(source.name, min(fetched_at, processed_at),
                                                 polling_seconds, not interrupted, cursor)
            except Exception as exc:
                self.database.finish_ingestion(run_id, "error", seen, created, f"{type(exc).__name__}: {exc}", search_kind=search_kind)
                self.database.mark_provider_poll(source.name, utc_now(), polling_seconds, False)
            totals["seen"] += seen
            totals["created"] += created
            totals["versions"] += versions
        totals["reactions"] = self.capture_due_reactions()
        totals["reaction_features"] = self.database.refresh_reaction_features(utc_now())
        analytics = self.database.refresh_decision_analytics(utc_now())
        totals["decision_traces"] = analytics["traces"]
        totals["shadow_signals"] = analytics["new_shadows"]
        self.database.refresh_shadow_outcomes(utc_now())
        return totals

    def _classify(self, event_id: int, event_version: int, event: Event, impact_score: float) -> int:
        started = utc_now()
        theses = self.classifier.classify(
            event, impact_score, event.analysis_completed_at, self.research_policy,
            self.database.reaction_context(event_id),
            self.database.liquidity_context(event_id),
        )
        written = self.database.store_theses(event_id, event_version, event.analysis_completed_at, theses)
        status = "rejected" if all(thesis.label.value == "NO_ACTION" for thesis in theses) else "candidate"
        self.database.store_classification_run(
            event_id, event_version, self.classifier.version, started, utc_now(), status,
            getattr(self.classifier, "last_usage", {}),
        )
        return written

    def classify_existing(self) -> dict[str, int]:
        events = self.database.unclassified_events(self.classifier.version)
        written = 0
        for row in events:
            event = Event(
                fingerprint=row["fingerprint"], provider=row["provider"], external_id=row["external_id"],
                canonical_url=row["canonical_url"], title=row["title"], summary=row["summary"],
                published_at=parse_timestamp(row["published_at"]), provider_time=parse_timestamp(row["provider_time"]),
                retrieved_at=parse_timestamp(row["retrieved_at"]),
                analysis_started_at=parse_timestamp(row["analysis_started_at"]),
                analysis_completed_at=parse_timestamp(row["analysis_completed_at"]), content_hash=row["content_hash"],
                authority=SourceAuthority(row["authority"]),
                exposures=tuple(Exposure(item["category"], item["symbol"], item["rationale"]) for item in row["exposures"]),
                category=row["category"], timing=EventTiming(row["timing"]),
                expected_release_at=parse_timestamp(row["expected_release_at"]),
                update_of_external_id=row["update_of_external_id"],
                source_metadata=json.loads(row["source_metadata_json"] or "{}"),
            )
            written += self._classify(int(row["id"]), int(row["latest_version"]), event, float(row["impact_score"]))
        return {"events": len(events), "theses": written}

    def enrich_existing(self, *, limit: int = 1000) -> dict[str, int]:
        if not self.asset_intelligence:
            return {"events": 0, "stock_impacts": 0, "exposures": 0}
        self.database.seed_asset_intelligence(self.asset_intelligence, utc_now())
        rows = self.database.events_missing_stock_intelligence(self.asset_intelligence.VERSION, limit=limit)
        impacts_written = exposures_written = 0
        for row in rows:
            event = Event(
                fingerprint=row["fingerprint"], provider=row["provider"], external_id=row["external_id"],
                canonical_url=row["canonical_url"], title=row["title"], summary=row["summary"],
                published_at=parse_timestamp(row["published_at"]), provider_time=parse_timestamp(row["provider_time"]),
                retrieved_at=parse_timestamp(row["retrieved_at"]),
                analysis_started_at=parse_timestamp(row["analysis_started_at"]),
                analysis_completed_at=parse_timestamp(row["analysis_completed_at"]), content_hash=row["content_hash"],
                authority=SourceAuthority(row["authority"]),
                exposures=tuple(Exposure(item["category"], item["symbol"], item["rationale"])
                                for item in row["exposures"]),
                category=row["category"], timing=EventTiming(row["timing"]),
                expected_release_at=parse_timestamp(row["expected_release_at"]),
                update_of_external_id=row["update_of_external_id"],
                source_metadata=json.loads(row["source_metadata_json"] or "{}"),
            )
            enriched, impacts = self.asset_intelligence.enrich_event(event)
            if impacts:
                impacts_written += self.database.store_stock_impacts(
                    int(row["id"]), int(row["latest_version"]), impacts, utc_now(), self.asset_intelligence.VERSION,
                )
                exposures_written += self.database.add_event_exposures(
                    int(row["id"]), int(row["latest_version"]), enriched.exposures,
                )
            self.database.mark_intelligence_evaluated(
                int(row["id"]), int(row["latest_version"]), self.asset_intelligence.VERSION, utc_now(), len(impacts),
            )
        return {"events": len(rows), "stock_impacts": impacts_written, "exposures": exposures_written}

    def capture_liquidity(self, event_id: int, event: Event) -> int:
        if self.market_data is None:
            return 0
        captured = 0
        for symbol in sorted({exposure.symbol for exposure in event.exposures}):
            requested = utc_now()
            try:
                bid, ask, observed_at = self.market_data.latest_quote(symbol)
                if (requested - observed_at).total_seconds() > self.research_policy.max_quote_age_seconds:
                    raise ValueError("stale market quote")
                self.database.store_liquidity(event_id, symbol, requested, observed_at, bid, ask, self.market_data.name)
                captured += 1
            except Exception as exc:
                self.database.fail_liquidity(event_id, symbol, requested, f"{type(exc).__name__}: {exc}")
        return captured

    def capture_due_reactions(self, now: datetime | None = None) -> int:
        if self.market_data is None:
            return 0
        captured = 0
        current = now or utc_now()
        for row in self.database.due_reactions(current):
            requested = utc_now()
            try:
                due_at = parse_timestamp(row["due_at"])
                if due_at is None:
                    raise ValueError("reaction schedule has an invalid due_at timestamp")
                allowed_lateness = max(120, min(600, int(row["horizon_seconds"]) // 4))
                lateness = (max(current, requested) - due_at).total_seconds()
                if lateness > allowed_lateness:
                    self.database.fail_reaction(
                        row["id"],
                        f"missed capture window by {lateness:.0f}s; historical price was not fabricated",
                        permanent=True,
                    )
                    continue
                price, observed_at = self.market_data.latest_trade(row["symbol"])
                completed = utc_now()
                if observed_at > completed:
                    raise ValueError("future market trade")
                if (completed - due_at).total_seconds() > allowed_lateness:
                    self.database.fail_reaction(row["id"], "capture expired during request", permanent=True)
                    continue
                if row["horizon_seconds"] > 0:
                    if observed_at < due_at:
                        raise ValueError("trade predates scheduled horizon")
                    baseline = next((parse_timestamp(r["observed_at"])
                                     for r in self.database.reaction_context(int(row["event_id"]))
                                     if r["symbol"] == row["symbol"] and r["horizon_seconds"] == -1), None)
                    if baseline is not None and observed_at <= baseline:
                        raise ValueError("trade does not follow detection baseline")
                age = (requested - observed_at).total_seconds()
                if age > 900:
                    raise ValueError(f"stale market trade ({age:.0f}s old)")
                self.database.store_reaction(
                    row["id"], row["event_id"], row["symbol"], row["horizon_seconds"],
                    requested, observed_at, price, self.market_data.name,
                )
                context = self.database.reaction_context(int(row["event_id"]))
                low, high = self.database.impact_range(int(row["event_id"]))
                assessment = assess_market_reaction(row["symbol"], context, low, high)
                self.database.store_reaction_assessment(int(row["event_id"]), requested, assessment)
                captured += 1
            except Exception as exc:
                permanent = int(row["attempts"]) >= 4
                self.database.fail_reaction(row["id"], f"{type(exc).__name__}: {exc}", permanent=permanent)
        self.database.refresh_prediction_outcomes(current)
        return captured

    def serve(self, poll_seconds: int) -> None:
        while True:
            self.run_once(force=False)
            time.sleep(poll_seconds)
