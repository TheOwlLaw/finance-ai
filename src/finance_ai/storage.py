from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from threading import local

from .analytics import (calibration_table, normalized_reason, reaction_features,
                        rejection_stage, signal_type_for)
from .impact import ImpactEstimate, title_similarity
from .evaluation import evaluate_directional_prediction, evaluate_relative_return
from .models import DecisionLabel, Event, IntentSide, IntentStatus, OrderIntent, ResearchThesis, SourceRecord
from .timeutils import isoformat, parse_timestamp, utc_now


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    authority TEXT NOT NULL,
    created_at TEXT NOT NULL,
    adapter_type TEXT NOT NULL DEFAULT '',
    polling_seconds INTEGER NOT NULL DEFAULT 60,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS raw_objects (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    content_hash TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    content BLOB NOT NULL,
    UNIQUE(source_id, content_hash)
);
CREATE TABLE IF NOT EXISTS ingestion_runs (
    id INTEGER PRIMARY KEY,
    provider TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL,
    records_seen INTEGER NOT NULL DEFAULT 0,
    records_created INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    fingerprint TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    first_retrieved_at TEXT NOT NULL,
    latest_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS event_versions (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    version INTEGER NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    published_at TEXT,
    provider_time TEXT,
    retrieved_at TEXT NOT NULL,
    analysis_started_at TEXT NOT NULL,
    analysis_completed_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    authority TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'other_official',
    timing TEXT NOT NULL DEFAULT 'unscheduled',
    expected_release_at TEXT,
    update_of_external_id TEXT,
    source_metadata_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(event_id, version),
    UNIQUE(event_id, content_hash)
);
CREATE TABLE IF NOT EXISTS event_exposures (
    event_id INTEGER NOT NULL REFERENCES events(id),
    version INTEGER NOT NULL,
    category TEXT NOT NULL,
    symbol TEXT NOT NULL,
    rationale TEXT NOT NULL,
    PRIMARY KEY(event_id, version, category, symbol)
);
CREATE TABLE IF NOT EXISTS reaction_schedule (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    horizon_seconds INTEGER NOT NULL,
    due_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    UNIQUE(event_id, symbol, horizon_seconds)
);
CREATE TABLE IF NOT EXISTS market_reactions (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    horizon_seconds INTEGER NOT NULL,
    requested_at TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    price REAL NOT NULL,
    provider TEXT NOT NULL,
    UNIQUE(event_id, symbol, horizon_seconds)
);
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT,
    created_at TEXT NOT NULL,
    as_of TEXT NOT NULL,
    label TEXT NOT NULL,
    horizon_seconds INTEGER,
    confidence REAL,
    rationale TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prediction_outcomes (
    prediction_id INTEGER PRIMARY KEY REFERENCES predictions(id),
    evaluated_at TEXT NOT NULL,
    actual_return REAL NOT NULL,
    direction_correct INTEGER NOT NULL CHECK(direction_correct IN (0, 1)),
    brier_score REAL NOT NULL CHECK(brier_score BETWEEN 0 AND 1),
    magnitude_error REAL NOT NULL CHECK(magnitude_error >= 0),
    baseline_observed_at TEXT NOT NULL,
    outcome_observed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS impact_estimates (
    event_id INTEGER PRIMARY KEY REFERENCES events(id),
    estimated_at TEXT NOT NULL,
    score REAL NOT NULL CHECK(score BETWEEN 0 AND 100),
    band TEXT NOT NULL,
    direction TEXT NOT NULL,
    expected_abs_move_low REAL NOT NULL,
    expected_abs_move_high REAL NOT NULL,
    horizon_seconds INTEGER NOT NULL,
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    method_version TEXT NOT NULL,
    factors_json TEXT NOT NULL,
    rationale TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS event_clusters (
    id INTEGER PRIMARY KEY,
    representative_title TEXT NOT NULL,
    category TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS event_cluster_members (
    cluster_id INTEGER NOT NULL REFERENCES event_clusters(id),
    event_id INTEGER NOT NULL UNIQUE REFERENCES events(id),
    similarity REAL NOT NULL,
    PRIMARY KEY(cluster_id, event_id)
);
CREATE TABLE IF NOT EXISTS research_theses (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    event_version INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    label TEXT NOT NULL,
    symbol TEXT,
    category TEXT,
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    horizon_seconds INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    causal_mechanism TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    counterarguments_json TEXT NOT NULL,
    gate_reasons_json TEXT NOT NULL,
    classifier_version TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    signal_type TEXT NOT NULL DEFAULT 'unclassified',
    direction TEXT NOT NULL DEFAULT 'uncertain',
    relationship_type TEXT,
    expected_move_low REAL,
    expected_move_high REAL,
    remaining_move_score REAL,
    UNIQUE(event_id, event_version, classifier_version, symbol, label)
);
CREATE TABLE IF NOT EXISTS classification_runs (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id),
    event_version INTEGER NOT NULL,
    classifier_version TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    status TEXT NOT NULL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    total_tokens INTEGER,
    UNIQUE(event_id, event_version, classifier_version)
);
CREATE TABLE IF NOT EXISTS reaction_assessments (
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    assessed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    observed_return REAL,
    expected_move_low REAL NOT NULL,
    expected_move_high REAL NOT NULL,
    remaining_edge REAL,
    rationale TEXT NOT NULL,
    PRIMARY KEY(event_id, symbol)
);
CREATE TABLE IF NOT EXISTS reaction_features (
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    calculated_at TEXT NOT NULL,
    initial_reaction_pct REAL,
    market_adjusted_reaction_pct REAL,
    abnormal_volume REAL,
    realized_volatility_change REAL,
    reaction_speed REAL,
    move_exhaustion_score REAL,
    remaining_move_score REAL,
    signal_decay REAL NOT NULL,
    expected_holding_period INTEGER NOT NULL,
    state TEXT NOT NULL,
    PRIMARY KEY(event_id, symbol)
);
CREATE TABLE IF NOT EXISTS liquidity_snapshots (
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    bid REAL NOT NULL,
    ask REAL NOT NULL,
    midpoint REAL NOT NULL,
    spread_bps REAL NOT NULL,
    provider TEXT NOT NULL,
    status TEXT NOT NULL,
    error TEXT,
    PRIMARY KEY(event_id, symbol)
);
CREATE TABLE IF NOT EXISTS scheduled_releases (
    id INTEGER PRIMARY KEY,
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    expected_release_at TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'upcoming',
    UNIQUE(provider, external_id)
);
CREATE TABLE IF NOT EXISTS provider_state (
    provider TEXT PRIMARY KEY,
    adapter_type TEXT NOT NULL,
    polling_seconds INTEGER NOT NULL,
    last_polled_at TEXT,
    last_success_at TEXT,
    next_poll_at TEXT,
    cursor TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS execution_control (
    id INTEGER PRIMARY KEY CHECK(id=1),
    frozen INTEGER NOT NULL DEFAULT 0,
    reason TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_trials (
    trial_id TEXT PRIMARY KEY,
    plan_hash TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    account_hash TEXT NOT NULL,
    armed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    first_session TEXT,
    last_rebalance_session TEXT,
    stop_reason TEXT
);
CREATE TABLE IF NOT EXISTS paper_trial_orders (
    client_order_id TEXT PRIMARY KEY,
    trial_id TEXT NOT NULL REFERENCES paper_trials(trial_id),
    leg TEXT NOT NULL CHECK(leg IN ('strategy','control')),
    execution_session TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK(side IN ('buy','sell')),
    notional REAL,
    quantity TEXT,
    status TEXT NOT NULL,
    broker_order_id TEXT UNIQUE,
    filled_qty REAL NOT NULL DEFAULT 0,
    filled_avg_price REAL,
    filled_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    raw_json TEXT
);
CREATE TABLE IF NOT EXISTS paper_trial_blocks (
    trial_id TEXT NOT NULL REFERENCES paper_trials(trial_id),
    session TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    cycles INTEGER NOT NULL,
    PRIMARY KEY(trial_id,session,status,reason)
);
CREATE TABLE IF NOT EXISTS paper_trial_quotes (
    client_order_id TEXT PRIMARY KEY REFERENCES paper_trial_orders(client_order_id),
    bid REAL NOT NULL CHECK(bid>0),
    ask REAL NOT NULL CHECK(ask>=bid),
    quoted_at TEXT NOT NULL,
    claimed_at TEXT NOT NULL,
    feed TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_trial_order_updates (
    payload_hash TEXT PRIMARY KEY,
    client_order_id TEXT NOT NULL REFERENCES paper_trial_orders(client_order_id),
    observed_at TEXT NOT NULL,
    raw_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_trial_signals (
    trial_id TEXT NOT NULL,
    signal_session TEXT NOT NULL,
    plan_hash TEXT NOT NULL,
    target TEXT,
    manifest_hash TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    PRIMARY KEY(trial_id,signal_session)
);
CREATE TABLE IF NOT EXISTS paper_trial_decisions (
    trial_id TEXT NOT NULL,
    execution_session TEXT NOT NULL,
    signal_session TEXT NOT NULL,
    target TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY(trial_id,execution_session)
);
CREATE TABLE IF NOT EXISTS paper_trial_reservations (
    symbol TEXT PRIMARY KEY,
    trial_id TEXT NOT NULL REFERENCES paper_trials(trial_id),
    reserved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_trial_marks (
    id INTEGER PRIMARY KEY,
    trial_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    execution_session TEXT NOT NULL,
    strategy_equity REAL NOT NULL,
    control_equity REAL NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_trial_leases (
    trial_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS order_intents (
    id INTEGER PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    thesis_id INTEGER NOT NULL REFERENCES research_theses(id),
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK(side IN ('buy','sell')),
    notional REAL NOT NULL CHECK(notional>0),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    status TEXT NOT NULL,
    approved_at TEXT,
    approved_by TEXT,
    last_error TEXT,
    intent_kind TEXT NOT NULL DEFAULT 'entry',
    parent_position_id INTEGER
);
CREATE TABLE IF NOT EXISTS risk_checks (
    id INTEGER PRIMARY KEY,
    intent_id INTEGER NOT NULL REFERENCES order_intents(id),
    checked_at TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    reasons_json TEXT NOT NULL,
    context_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS broker_orders (
    broker_order_id TEXT PRIMARY KEY,
    intent_id INTEGER NOT NULL UNIQUE REFERENCES order_intents(id),
    client_order_id TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL,
    submitted_at TEXT,
    filled_at TEXT,
    filled_qty REAL,
    filled_avg_price REAL,
    raw_json TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS broker_snapshots (
    id INTEGER PRIMARY KEY,
    captured_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    external_id TEXT,
    payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_performance_runs (
    id INTEGER PRIMARY KEY,
    captured_at TEXT NOT NULL,
    account_hash TEXT NOT NULL,
    benchmark TEXT NOT NULL,
    manifest_hash TEXT NOT NULL UNIQUE,
    evidence_json TEXT NOT NULL,
    report_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS forecast_pair_evaluations (
    prediction_id INTEGER NOT NULL REFERENCES predictions(id),
    policy_hash TEXT NOT NULL,
    attempted_at TEXT NOT NULL,
    status TEXT NOT NULL,
    manifest_hash TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    score_json TEXT,
    PRIMARY KEY(prediction_id,policy_hash)
);
CREATE TABLE IF NOT EXISTS forecast_pair_attempts (
    id INTEGER PRIMARY KEY,
    prediction_id INTEGER NOT NULL REFERENCES predictions(id),
    policy_hash TEXT NOT NULL,
    attempted_at TEXT NOT NULL,
    status TEXT NOT NULL,
    manifest_hash TEXT NOT NULL UNIQUE,
    evidence_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reconciliation_runs (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    mismatch_count INTEGER NOT NULL,
    details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS automation_decisions (
    id INTEGER PRIMARY KEY,
    thesis_id INTEGER REFERENCES research_theses(id),
    decided_at TEXT NOT NULL,
    decision TEXT NOT NULL,
    reasons_json TEXT NOT NULL,
    intent_id INTEGER REFERENCES order_intents(id),
    UNIQUE(thesis_id)
);
CREATE TABLE IF NOT EXISTS automation_runs (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    entries_submitted INTEGER NOT NULL,
    exits_submitted INTEGER NOT NULL,
    decisions_rejected INTEGER NOT NULL,
    details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS managed_paper_positions (
    id INTEGER PRIMARY KEY,
    entry_intent_id INTEGER NOT NULL UNIQUE REFERENCES order_intents(id),
    exit_intent_id INTEGER UNIQUE REFERENCES order_intents(id),
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    quantity REAL NOT NULL,
    entry_price REAL NOT NULL,
    opened_at TEXT NOT NULL,
    exit_due_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    closed_at TEXT,
    exit_reason TEXT
);
CREATE TABLE IF NOT EXISTS replay_runs (
    id INTEGER PRIMARY KEY,
    manifest_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    as_of TEXT NOT NULL,
    config_json TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    supported_events INTEGER NOT NULL,
    unsupported_events INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS replay_results (
    run_id INTEGER NOT NULL REFERENCES replay_runs(id),
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    label TEXT NOT NULL,
    entry_horizon_seconds INTEGER,
    exit_horizon_seconds INTEGER NOT NULL,
    entry_price REAL,
    exit_price REAL,
    gross_return REAL,
    net_return REAL,
    status TEXT NOT NULL,
    reason TEXT,
    PRIMARY KEY(run_id, event_id, symbol)
);
CREATE TABLE IF NOT EXISTS long_term_facts (
    id INTEGER PRIMARY KEY,
    symbol TEXT NOT NULL,
    metric TEXT NOT NULL,
    value REAL NOT NULL,
    period_end TEXT NOT NULL,
    available_at TEXT NOT NULL,
    accession TEXT NOT NULL,
    source TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    UNIQUE(symbol, metric, period_end, accession)
);
CREATE TABLE IF NOT EXISTS assets (
    symbol TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    exchange TEXT NOT NULL DEFAULT '',
    sector TEXT NOT NULL DEFAULT '',
    industry TEXT NOT NULL DEFAULT '',
    cik TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS asset_facts (
    id INTEGER PRIMARY KEY,
    symbol TEXT NOT NULL REFERENCES assets(symbol),
    fact_type TEXT NOT NULL,
    value_json TEXT NOT NULL,
    source_url TEXT NOT NULL,
    available_at TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    expires_at TEXT,
    UNIQUE(symbol, fact_type, available_at, source_url)
);
CREATE TABLE IF NOT EXISTS asset_relationships (
    id INTEGER PRIMARY KEY,
    source_symbol TEXT NOT NULL REFERENCES assets(symbol),
    target TEXT NOT NULL,
    relationship_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    evidence_url TEXT NOT NULL,
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    valid_from TEXT NOT NULL,
    valid_to TEXT,
    last_verified_at TEXT NOT NULL,
    UNIQUE(source_symbol, target, relationship_type, evidence_url)
);
CREATE TABLE IF NOT EXISTS event_stock_impacts (
    event_id INTEGER NOT NULL REFERENCES events(id),
    event_version INTEGER NOT NULL,
    symbol TEXT NOT NULL REFERENCES assets(symbol),
    mechanism TEXT NOT NULL,
    direction TEXT NOT NULL,
    effect_type TEXT NOT NULL,
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    horizon_seconds INTEGER NOT NULL,
    causal_chain TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    discovery_path TEXT NOT NULL,
    intelligence_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(event_id, event_version, symbol, mechanism, effect_type)
);
CREATE TABLE IF NOT EXISTS intelligence_evaluations (
    event_id INTEGER NOT NULL REFERENCES events(id),
    event_version INTEGER NOT NULL,
    intelligence_version TEXT NOT NULL,
    evaluated_at TEXT NOT NULL,
    impacts_found INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(event_id, event_version, intelligence_version)
);
CREATE TABLE IF NOT EXISTS long_term_recommendations (
    id INTEGER PRIMARY KEY,
    as_of TEXT NOT NULL,
    symbol TEXT NOT NULL,
    score REAL NOT NULL,
    target_weight REAL NOT NULL,
    feature_version TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT,
    updated_at TEXT,
    invalidation_reason TEXT,
    UNIQUE(as_of, symbol, feature_version)
);
CREATE TABLE IF NOT EXISTS strategy_books (
    name TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS strategy_targets (
    book_name TEXT NOT NULL REFERENCES strategy_books(name),
    symbol TEXT NOT NULL,
    target_weight REAL NOT NULL,
    score REAL NOT NULL,
    as_of TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY(book_name, symbol)
);
CREATE TABLE IF NOT EXISTS backtest_runs (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    engine_version TEXT NOT NULL,
    manifest_hash TEXT NOT NULL UNIQUE,
    config_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    ending_equity REAL NOT NULL,
    benchmark_return REAL
);
CREATE TABLE IF NOT EXISTS operational_alerts (
    id INTEGER PRIMARY KEY,
    fingerprint TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    severity TEXT NOT NULL,
    component TEXT NOT NULL,
    message TEXT NOT NULL,
    resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS decision_traces (
    thesis_id INTEGER PRIMARY KEY REFERENCES research_theses(id),
    event_id INTEGER NOT NULL REFERENCES events(id),
    reconstructed_at TEXT NOT NULL,
    source_credibility REAL NOT NULL CHECK(source_credibility BETWEEN 0 AND 1),
    impact_score REAL NOT NULL,
    mapping_confidence REAL,
    signal_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    expected_move_low REAL NOT NULL,
    expected_move_high REAL NOT NULL,
    freshness_seconds REAL NOT NULL,
    reaction_status TEXT,
    remaining_move_score REAL,
    rejection_stage TEXT,
    final_action TEXT NOT NULL,
    reasons_json TEXT NOT NULL,
    details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS shadow_signals (
    id INTEGER PRIMARY KEY,
    thesis_id INTEGER NOT NULL REFERENCES research_theses(id),
    event_id INTEGER NOT NULL REFERENCES events(id),
    symbol TEXT NOT NULL,
    created_at TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    proposed_side TEXT NOT NULL CHECK(proposed_side IN ('buy','sell')),
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    proposed_notional REAL NOT NULL CHECK(proposed_notional > 0),
    proposed_entry REAL,
    failed_gate TEXT NOT NULL,
    hypothetical INTEGER NOT NULL DEFAULT 1 CHECK(hypothetical=1),
    evaluation_status TEXT NOT NULL DEFAULT 'pending',
    outcomes_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(thesis_id, symbol)
);
CREATE TABLE IF NOT EXISTS trade_dossiers (
    intent_id INTEGER PRIMARY KEY REFERENCES order_intents(id),
    created_at TEXT NOT NULL,
    dossier_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS universe_members (
    symbol TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    asset_type TEXT NOT NULL,
    sector TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL,
    source_name TEXT NOT NULL,
    PRIMARY KEY(symbol, effective_from, source_name)
);
CREATE INDEX IF NOT EXISTS idx_schedule_due ON reaction_schedule(status, due_at);
CREATE INDEX IF NOT EXISTS idx_event_versions_retrieved ON event_versions(retrieved_at DESC);
CREATE INDEX IF NOT EXISTS idx_impact_score ON impact_estimates(score DESC);
CREATE INDEX IF NOT EXISTS idx_asset_relationship_target ON asset_relationships(relationship_type, target);
CREATE INDEX IF NOT EXISTS idx_event_stock_impact ON event_stock_impacts(event_id, confidence DESC);
CREATE INDEX IF NOT EXISTS idx_decision_trace_stage ON decision_traces(rejection_stage, final_action);
CREATE INDEX IF NOT EXISTS idx_shadow_status ON shadow_signals(evaluation_status, created_at);
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._ingestion = local()

    @contextmanager
    def ingestion_session(self):
        """Reuse one idle handle on this thread, never a transaction."""
        with self.connect() as connection:
            self._ingestion.idle = connection
            try:
                yield
            finally:
                self._ingestion.idle = None

    @contextmanager
    def connect(self):
        idle = getattr(self._ingestion, 'idle', None)
        if idle is not None:
            # Nested calls must still see only committed writes.
            self._ingestion.idle = None
            try:
                with idle:
                    yield idle
            finally:
                self._ingestion.idle = idle
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            self._ensure_column(connection, "ingestion_runs", "search_kind", "TEXT")
            self._ensure_column(connection, "sources", "adapter_type", "TEXT NOT NULL DEFAULT ''")
            self._ensure_column(connection, "sources", "polling_seconds", "INTEGER NOT NULL DEFAULT 60")
            self._ensure_column(connection, "sources", "metadata_json", "TEXT NOT NULL DEFAULT '{}'")
            self._ensure_column(connection, "event_versions", "category", "TEXT NOT NULL DEFAULT 'other_official'")
            self._ensure_column(connection, "event_versions", "timing", "TEXT NOT NULL DEFAULT 'unscheduled'")
            self._ensure_column(connection, "event_versions", "expected_release_at", "TEXT")
            self._ensure_column(connection, "event_versions", "update_of_external_id", "TEXT")
            self._ensure_column(connection, "event_versions", "source_metadata_json", "TEXT NOT NULL DEFAULT '{}'")
            self._ensure_column(connection, "provider_state", "active", "INTEGER NOT NULL DEFAULT 1")
            self._ensure_column(connection, "order_intents", "intent_kind", "TEXT NOT NULL DEFAULT 'entry'")
            self._ensure_column(connection, "order_intents", "parent_position_id", "INTEGER")
            self._ensure_column(connection, "long_term_recommendations", "created_at", "TEXT")
            self._ensure_column(connection, "long_term_recommendations", "updated_at", "TEXT")
            self._ensure_column(connection, "long_term_recommendations", "invalidation_reason", "TEXT")
            self._ensure_column(connection, "managed_paper_positions", "exit_reason", "TEXT")
            self._ensure_column(connection, "research_theses", "signal_type", "TEXT NOT NULL DEFAULT 'unclassified'")
            self._ensure_column(connection, "research_theses", "direction", "TEXT NOT NULL DEFAULT 'uncertain'")
            self._ensure_column(connection, "research_theses", "relationship_type", "TEXT")
            self._ensure_column(connection, "research_theses", "expected_move_low", "REAL")
            self._ensure_column(connection, "research_theses", "expected_move_high", "REAL")
            self._ensure_column(connection, "research_theses", "remaining_move_score", "REAL")

    @staticmethod
    def _ensure_column(connection, table: str, column: str, definition: str) -> None:
        existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        if column not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def register_provider(self, name: str, adapter_type: str, polling_seconds: int, metadata: dict) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO provider_state(provider, adapter_type, polling_seconds, metadata_json)
                   VALUES (?, ?, ?, ?) ON CONFLICT(provider) DO UPDATE SET adapter_type=excluded.adapter_type,
                   polling_seconds=excluded.polling_seconds, metadata_json=excluded.metadata_json, active=1""",
                (name, adapter_type, polling_seconds, json.dumps(metadata, sort_keys=True)),
            )

    def set_active_providers(self, names: list[str]) -> None:
        with self.connect() as connection:
            connection.execute("UPDATE provider_state SET active=0")
            connection.executemany("UPDATE provider_state SET active=1 WHERE provider=?", ((name,) for name in names))

    def remove_invalid_derived_symbols(self) -> int:
        """Remove derived rows for identifiers rejected by the execution symbol grammar.

        Historical theses remain immutable; a new classifier version can then
        evaluate the corrected exposure set without erasing the audit trail.
        """
        with self.connect() as connection:
            symbols = {row[0] for row in connection.execute(
                """SELECT symbol FROM event_exposures UNION SELECT symbol FROM event_stock_impacts
                   UNION SELECT symbol FROM liquidity_snapshots"""
            )}
            invalid = sorted(symbol for symbol in symbols if not re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", symbol))
            if not invalid:
                return 0
            placeholders = ",".join("?" for _ in invalid)
            for table in ("reaction_features", "reaction_assessments", "market_reactions", "reaction_schedule",
                          "liquidity_snapshots", "event_stock_impacts", "event_exposures"):
                connection.execute(f"DELETE FROM {table} WHERE symbol IN ({placeholders})", invalid)
            return len(invalid)

    def remove_invalid_derived_symbols(self) -> int:
        """Remove derived rows for identifiers rejected by the execution symbol grammar.

        Historical theses remain immutable; a new classifier version can then
        evaluate the corrected exposure set without erasing the audit trail.
        """
        with self.connect() as connection:
            symbols = {row[0] for row in connection.execute(
                """SELECT symbol FROM event_exposures UNION SELECT symbol FROM event_stock_impacts
                   UNION SELECT symbol FROM liquidity_snapshots"""
            )}
            invalid = sorted(symbol for symbol in symbols if not re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", symbol))
            if not invalid:
                return 0
            placeholders = ",".join("?" for _ in invalid)
            for table in ("reaction_features", "reaction_assessments", "market_reactions", "reaction_schedule",
                          "liquidity_snapshots", "event_stock_impacts", "event_exposures"):
                connection.execute(f"DELETE FROM {table} WHERE symbol IN ({placeholders})", invalid)
            return len(invalid)

    def seed_asset_intelligence(self, intelligence, verified_at: datetime) -> None:
        with self.connect() as connection:
            for asset in intelligence.assets.values():
                connection.execute(
                    """INSERT INTO assets(symbol,name,asset_type,exchange,sector,industry,cik,updated_at)
                       VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(symbol) DO UPDATE SET name=excluded.name,
                       asset_type=excluded.asset_type,exchange=excluded.exchange,sector=excluded.sector,
                       industry=excluded.industry,cik=excluded.cik,updated_at=excluded.updated_at""",
                    (asset.symbol.upper(), asset.name, asset.asset_type, asset.exchange, asset.sector,
                     asset.industry, asset.cik, isoformat(verified_at)),
                )
            for relation in intelligence.relationships:
                connection.execute(
                    """INSERT INTO asset_relationships(source_symbol,target,relationship_type,direction,
                       evidence_url,confidence,valid_from,valid_to,last_verified_at) VALUES (?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(source_symbol,target,relationship_type,evidence_url) DO UPDATE SET
                       direction=excluded.direction,confidence=excluded.confidence,valid_from=excluded.valid_from,
                       valid_to=excluded.valid_to,last_verified_at=excluded.last_verified_at""",
                    (relation.source_symbol, relation.target, relation.relationship_type, relation.direction,
                     relation.evidence_url, relation.confidence, isoformat(relation.valid_from),
                     isoformat(relation.valid_to) if relation.valid_to else None, isoformat(verified_at)),
                )

    def store_asset_facts(self, facts, retrieved_at: datetime) -> int:
        written = 0
        with self.connect() as connection:
            for fact in facts:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO asset_facts(symbol,fact_type,value_json,source_url,available_at,
                       retrieved_at,confidence,expires_at) VALUES (?,?,?,?,?,?,?,?)""",
                    (fact.symbol.upper(), fact.fact_type, json.dumps(fact.value, sort_keys=True), fact.source_url,
                     isoformat(fact.available_at), isoformat(retrieved_at), fact.confidence,
                     isoformat(fact.expires_at) if fact.expires_at else None),
                )
                written += cursor.rowcount
        return written

    def store_stock_impacts(self, event_id: int, event_version: int, impacts, created_at: datetime,
                            intelligence_version: str) -> int:
        written = 0
        with self.connect() as connection:
            for impact in impacts:
                cursor = connection.execute(
                    """INSERT OR REPLACE INTO event_stock_impacts(event_id,event_version,symbol,mechanism,
                       direction,effect_type,confidence,horizon_seconds,causal_chain,evidence_json,
                       discovery_path,intelligence_version,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (event_id, event_version, impact.symbol, impact.mechanism, impact.direction,
                     impact.effect_type, impact.confidence, impact.horizon_seconds, impact.causal_chain,
                     json.dumps(impact.evidence), impact.discovery_path, intelligence_version, isoformat(created_at)),
                )
                written += cursor.rowcount
        return written

    def events_missing_stock_intelligence(self, intelligence_version: str, limit: int = 1000) -> list[dict]:
        """Return current event versions not yet evaluated by this intelligence version."""
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT e.id, e.fingerprint, e.provider, e.external_id, e.canonical_url, e.latest_version,
                   v.title, v.summary, v.published_at, v.provider_time, v.retrieved_at,
                   v.analysis_started_at, v.analysis_completed_at, v.content_hash, v.authority,
                   v.category, v.timing, v.expected_release_at, v.update_of_external_id, v.source_metadata_json
                   FROM events e JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                   WHERE NOT EXISTS (
                       SELECT 1 FROM intelligence_evaluations i WHERE i.event_id=e.id
                       AND i.event_version=e.latest_version AND i.intelligence_version=?
                   ) ORDER BY v.retrieved_at DESC LIMIT ?""",
                (intelligence_version, limit),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["exposures"] = [dict(exposure) for exposure in connection.execute(
                    """SELECT category, symbol, rationale FROM event_exposures
                       WHERE event_id=? AND version=? ORDER BY category, symbol""",
                    (row["id"], row["latest_version"]),
                )]
                result.append(item)
            return result

    def mark_intelligence_evaluated(self, event_id: int, event_version: int, intelligence_version: str,
                                    evaluated_at: datetime, impacts_found: int) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT OR REPLACE INTO intelligence_evaluations(event_id,event_version,intelligence_version,
                   evaluated_at,impacts_found) VALUES (?,?,?,?,?)""",
                (event_id, event_version, intelligence_version, isoformat(evaluated_at), impacts_found),
            )

    def add_event_exposures(self, event_id: int, event_version: int, exposures) -> int:
        written = 0
        with self.connect() as connection:
            for exposure in exposures:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO event_exposures(event_id,version,category,symbol,rationale)
                       VALUES (?,?,?,?,?)""",
                    (event_id, event_version, exposure.category, exposure.symbol, exposure.rationale),
                )
                written += cursor.rowcount
        return written

    def next_news_provider(self, names, now):
        """Share one scheduled news slot, including across worker restarts."""
        with self.connect() as c:
            stamps = {r[0]:parse_timestamp(r[1]) for r in c.execute(
                "SELECT provider,last_polled_at FROM provider_state") if r[0] in names}
            if any(t and (now-t).total_seconds()<60 for t in stamps.values()):
                return None
            if names and all(stamps.get(n) for n in names):
                # One recovery turn for an isolated failure. An unpolled feed
                # or two consecutive attempts by the same feed take precedence.
                slots = ','.join('?' for _ in names)
                recent = c.execute(f"""SELECT provider,status FROM ingestion_runs
                    WHERE provider IN ({slots}) AND status!='running'
                    ORDER BY id DESC LIMIT 2""",tuple(names)).fetchall()
                if (len(recent)==2 and recent[0][1]=='error' and recent[1][1]=='ok'
                        and recent[0][0]!=recent[1][0]):
                    return recent[0][0]
        # Never-polled feeds go first, then the oldest attempted feed.
        return min(names,key=lambda n:(stamps.get(n) is not None, stamps.get(n), n))

    def provider_due(self, provider: str, now: datetime) -> bool:
        with self.connect() as connection:
            row = connection.execute("SELECT next_poll_at FROM provider_state WHERE provider=?", (provider,)).fetchone()
            due = parse_timestamp(row[0]) if row and row[0] else None
            return due is None or due <= now

    def mark_provider_poll(self, provider: str, when: datetime, polling_seconds: int, success: bool,
                           cursor: str | None = None) -> None:
        next_poll = datetime.fromtimestamp(when.timestamp() + polling_seconds, tz=when.tzinfo)
        with self.connect() as connection:
            connection.execute(
                """UPDATE provider_state SET last_polled_at=?, last_success_at=CASE WHEN ? THEN ? ELSE last_success_at END,
                   next_poll_at=?, cursor=COALESCE(?, cursor) WHERE provider=?""",
                (isoformat(when), success, isoformat(when), isoformat(next_poll), cursor, provider),
            )

    def store_scheduled_releases(self, releases, observed_at: datetime) -> int:
        written = 0
        with self.connect() as connection:
            releases = list(releases)
            # Retire provisional monthly rows when the national feed covers January.
            january = {}
            for item in releases:
                if item.provider == 'BLS' and item.expected_release_at.month == 1:
                    january.setdefault(item.expected_release_at.year, []).append(item)
                if item.provider == 'BEA' and item.source_metadata.get('uid'):
                    connection.execute("""UPDATE scheduled_releases SET status='superseded'
                        WHERE provider='BEA' AND status='upcoming' AND external_id!=?
                        AND json_extract(metadata_json,'$.uid')=?""",
                        (item.external_id,item.source_metadata['uid']))
            for year, items in january.items():
                if {'cpi','jobs','ppi'}.issubset({r.category for r in items}):
                    connection.execute("""UPDATE scheduled_releases SET status='superseded'
                        WHERE provider='BLS' AND status='upcoming' AND external_id LIKE ?""",
                        (f'january-{year}-%',))
            calendars = {}
            for item in releases:
                if (item.provider == 'Federal Reserve'
                        and item.source_metadata.get('calendar_version') == 'fomc-regular-v2'):
                    calendars.setdefault(item.expected_release_at.year, set()).add(item.external_id)
            for year, ids in calendars.items():
                if len(ids) != 8:
                    raise ValueError('Partial regular FOMC calendar')
                placeholders = ','.join('?' for _ in ids)
                connection.execute(
                    f"""UPDATE scheduled_releases SET status='superseded'
                        WHERE provider='Federal Reserve' AND external_id LIKE ?
                        AND category='monetary_policy' AND external_id NOT IN ({placeholders})
                        AND status!='superseded'""", (f'fomc-{year}-%', *sorted(ids)))
            for release in releases:
                cursor = connection.execute(
                    """INSERT INTO scheduled_releases(provider, external_id, title, category, expected_release_at,
                       canonical_url, metadata_json, first_seen_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(provider, external_id) DO UPDATE SET title=excluded.title, category=excluded.category,
                       expected_release_at=excluded.expected_release_at, canonical_url=excluded.canonical_url,
                       metadata_json=excluded.metadata_json, last_seen_at=excluded.last_seen_at,
                       status=CASE WHEN scheduled_releases.status='superseded' THEN 'upcoming'
                                   ELSE scheduled_releases.status END""",
                    (release.provider, release.external_id, release.title, release.category,
                     isoformat(release.expected_release_at), release.canonical_url,
                     json.dumps(release.source_metadata, sort_keys=True), isoformat(observed_at), isoformat(observed_at)),
                )
                written += int(cursor.rowcount > 0)
        return written

    def match_scheduled_release(self, provider: str, category: str, title: str, event_time: datetime):
        if category == "other_official":
            return None
        window_start = datetime.fromtimestamp(event_time.timestamp() - 43200, tz=event_time.tzinfo)
        window_end = datetime.fromtimestamp(event_time.timestamp() + 43200, tz=event_time.tzinfo)
        with self.connect() as connection:
            candidates = connection.execute(
                """SELECT external_id, expected_release_at FROM scheduled_releases
                   WHERE provider=? AND category=? AND status!='superseded' AND expected_release_at BETWEEN ? AND ?
                   ORDER BY ABS(julianday(expected_release_at)-julianday(?)) LIMIT 5""",
                (provider, category, isoformat(window_start), isoformat(window_end), isoformat(event_time)),
            ).fetchall()
            row = next((candidate for candidate in candidates if title_similarity(
                title, connection.execute(
                    "SELECT title FROM scheduled_releases WHERE provider=? AND external_id=?",
                    (provider, candidate["external_id"]),
                ).fetchone()[0],
            ) >= 0.35), None)
            if row:
                connection.execute(
                    "UPDATE scheduled_releases SET status='published', last_seen_at=? WHERE provider=? AND external_id=?",
                    (isoformat(event_time), provider, row["external_id"]),
                )
            return dict(row) if row else None

    def execution_frozen(self) -> bool:
        with self.connect() as connection:
            row = connection.execute("SELECT frozen FROM execution_control WHERE id=1").fetchone()
            return bool(row and row["frozen"])

    def thesis_for_execution(self, thesis_id: int):
        with self.connect() as connection:
            row = connection.execute(
                "SELECT id, label, symbol, expires_at FROM research_theses WHERE id=?", (thesis_id,),
            ).fetchone()
            return dict(row) if row else None

    def set_execution_frozen(self, frozen: bool, reason: str | None = None) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO execution_control(id, frozen, reason, updated_at) VALUES (1, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET frozen=excluded.frozen, reason=excluded.reason,
                   updated_at=excluded.updated_at""",
                (int(frozen), reason, isoformat(utc_now())),
            )

    def freeze_for_provider_failure(self) -> None:
        # A transient outage must never replace an existing, non-recoverable hold.
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO execution_control(id, frozen, reason, updated_at)
                   VALUES (1, 1, 'official provider health failure', ?)
                   ON CONFLICT(id) DO UPDATE SET frozen=1, reason=excluded.reason,
                   updated_at=excluded.updated_at WHERE execution_control.frozen=0""",
                (isoformat(utc_now()),),
            )

    def clear_execution_freeze_if_reason(self, reason: str) -> bool:
        with self.connect() as connection:
            cursor = connection.execute(
                """UPDATE execution_control SET frozen=0, reason='automatic recovery after healthy providers',
                   updated_at=? WHERE id=1 AND frozen=1 AND reason=?""",
                (isoformat(utc_now()), reason),
            )
            return cursor.rowcount == 1

    def create_order_intent(self, intent: OrderIntent) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO order_intents(idempotency_key, thesis_id, symbol, side, notional,
                   created_at, expires_at, status, intent_kind, parent_position_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(idempotency_key) DO NOTHING""",
                (intent.idempotency_key, intent.thesis_id, intent.symbol, intent.side.value, intent.notional,
                 isoformat(intent.created_at), isoformat(intent.expires_at), intent.status.value,
                 intent.intent_kind, intent.parent_position_id),
            )
            row = connection.execute(
                "SELECT id FROM order_intents WHERE idempotency_key=?", (intent.idempotency_key,),
            ).fetchone()
            if not row:
                raise RuntimeError("failed to create order intent")
            return int(row["id"])

    def order_intent(self, intent_id: int) -> OrderIntent | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM order_intents WHERE id=?", (intent_id,)).fetchone()
        if not row:
            return None
        return OrderIntent(
            row["idempotency_key"], int(row["thesis_id"]), row["symbol"], IntentSide(row["side"]),
            float(row["notional"]), parse_timestamp(row["created_at"]), parse_timestamp(row["expires_at"]),
            IntentStatus(row["status"]), row["intent_kind"], row["parent_position_id"],
        )

    def transition_intent(self, intent_id: int, status: IntentStatus, when: datetime,
                          error: str | None = None, approved_by: str | None = None) -> None:
        with self.connect() as connection:
            current = connection.execute("SELECT status FROM order_intents WHERE id=?", (intent_id,)).fetchone()
            if not current:
                raise ValueError("order intent does not exist")
            allowed = {
                "draft": {"approved", "rejected", "error"}, "approved": {"submitted", "error"},
                "submitted": {"partially_filled", "filled", "canceled", "error"},
                "partially_filled": {"partially_filled", "filled", "canceled", "error"},
            }
            if status.value not in allowed.get(current["status"], set()):
                raise ValueError(f"invalid intent transition {current['status']} -> {status.value}")
            connection.execute(
                """UPDATE order_intents SET status=?, approved_at=CASE WHEN ?='approved' THEN ? ELSE approved_at END,
                   approved_by=COALESCE(?, approved_by), last_error=? WHERE id=?""",
                (status.value, status.value, isoformat(when), approved_by, error, intent_id),
            )

    def record_risk_check(self, intent_id: int, checked_at: datetime, allowed: bool,
                          reasons: list[str], context: dict) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO risk_checks(intent_id, checked_at, allowed, reasons_json, context_json) VALUES (?, ?, ?, ?, ?)",
                (intent_id, isoformat(checked_at), int(allowed), json.dumps(reasons), json.dumps(context, sort_keys=True)),
            )

    def record_broker_order(self, intent_id: int, order: dict, observed_at: datetime) -> None:
        with self.connect() as connection:
            self._record_broker_order(connection, intent_id, order, observed_at)

    @staticmethod
    def _record_broker_order(connection, intent_id: int, order: dict, observed_at: datetime) -> None:
        broker_id = str(order.get("id") or "")
        if not broker_id:
            raise ValueError("broker order response lacked an id")
        connection.execute(
                """INSERT INTO broker_orders(broker_order_id, intent_id, client_order_id, status, submitted_at,
                   filled_at, filled_qty, filled_avg_price, raw_json, last_seen_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(broker_order_id) DO UPDATE SET status=excluded.status, filled_at=excluded.filled_at,
                   filled_qty=excluded.filled_qty, filled_avg_price=excluded.filled_avg_price,
                   raw_json=excluded.raw_json, last_seen_at=excluded.last_seen_at""",
                (broker_id, intent_id, str(order.get("client_order_id") or ""), order.get("status", "accepted"),
                 order.get("submitted_at"), order.get("filled_at"), order.get("filled_qty"),
                 order.get("filled_avg_price"), json.dumps(order, sort_keys=True), isoformat(observed_at)),
            )

    def create_trade_dossier(self, intent_id: int, created_at: datetime) -> None:
        with self.connect() as connection:
            row = connection.execute(
                """SELECT i.id AS intent_id,i.symbol,i.side,i.notional,i.intent_kind,i.created_at AS intent_created_at,
                          t.event_id,t.label,t.confidence,t.horizon_seconds,t.causal_mechanism,
                          t.evidence_json,t.counterarguments_json,t.gate_reasons_json,
                          e.provider,e.canonical_url,v.title,v.published_at,v.retrieved_at,
                          x.score AS impact_score,x.expected_abs_move_low,x.expected_abs_move_high,
                          a.status AS reaction_status,a.observed_return,a.remaining_edge,
                          r.allowed,r.reasons_json AS risk_reasons,r.context_json AS risk_context,
                          b.broker_order_id,b.status AS broker_status,b.submitted_at,b.filled_at,
                          b.filled_qty,b.filled_avg_price
                   FROM order_intents i JOIN research_theses t ON t.id=i.thesis_id
                   JOIN events e ON e.id=t.event_id
                   JOIN event_versions v ON v.event_id=t.event_id AND v.version=t.event_version
                   JOIN impact_estimates x ON x.event_id=t.event_id
                   LEFT JOIN reaction_assessments a ON a.event_id=t.event_id AND a.symbol=t.symbol
                   LEFT JOIN risk_checks r ON r.id=(SELECT MAX(id) FROM risk_checks WHERE intent_id=i.id)
                   LEFT JOIN broker_orders b ON b.intent_id=i.id WHERE i.id=?""", (intent_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown intent {intent_id}")
            dossier = dict(row)
            connection.execute(
                """INSERT INTO trade_dossiers(intent_id,created_at,dossier_json) VALUES (?,?,?)
                   ON CONFLICT(intent_id) DO UPDATE SET created_at=excluded.created_at,
                   dossier_json=excluded.dossier_json""",
                (intent_id, isoformat(created_at), json.dumps(dossier, sort_keys=True)),
            )

    def broker_order_id(self, intent_id: int) -> str | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT broker_order_id FROM broker_orders WHERE intent_id=?", (intent_id,),
            ).fetchone()
            return row["broker_order_id"] if row else None

    def automation_candidates(self, now: datetime, categories: tuple[str, ...], min_confidence: float) -> list[dict]:
        if not categories:
            return []
        placeholders = ",".join("?" for _ in categories)
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(
                f"""SELECT t.id AS thesis_id, t.event_id, t.label, t.symbol, t.category, t.confidence, t.expires_at
                    FROM research_theses t
                    LEFT JOIN automation_decisions d ON d.thesis_id=t.id
                    LEFT JOIN reaction_assessments a ON a.event_id=t.event_id AND a.symbol=t.symbol
                    WHERE d.id IS NULL AND t.label IN ('LONG_CANDIDATE','SHORT_CANDIDATE')
                    AND t.expires_at>? AND t.confidence>=? AND t.category IN ({placeholders})
                    AND COALESCE(a.status, '')!='move_exhausted'
                    ORDER BY t.confidence DESC, t.created_at ASC""",
                (isoformat(now), min_confidence, *categories),
            )]

    def providers_healthy(self) -> bool:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT r.status FROM provider_state p LEFT JOIN ingestion_runs r
                   ON r.id=(SELECT MAX(i.id) FROM ingestion_runs i
                            WHERE i.provider=p.provider AND i.status!='running')
                   WHERE p.active=1"""
            ).fetchall()
            return bool(rows) and all(row["status"] == "ok" for row in rows)

    def automation_usage(self, day_start: datetime) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                """SELECT COUNT(*) AS orders, COALESCE(SUM(notional),0) AS notional
                   FROM order_intents WHERE intent_kind='entry' AND approved_by='phase4-policy'
                   AND status IN ('approved','submitted','partially_filled','filled') AND created_at>=?""",
                (isoformat(day_start),),
            ).fetchone()
            open_positions = connection.execute(
                "SELECT COUNT(*) FROM managed_paper_positions WHERE status IN ('open','exit_pending')"
            ).fetchone()[0]
            return {"orders": int(row["orders"]), "notional": float(row["notional"]),
                    "open_positions": int(open_positions)}

    def symbol_in_cooldown(self, symbol: str, since: datetime) -> bool:
        with self.connect() as connection:
            return connection.execute(
                """SELECT 1 FROM order_intents WHERE symbol=? AND intent_kind='entry'
                   AND approved_by='phase4-policy' AND created_at>=? LIMIT 1""",
                (symbol, isoformat(since)),
            ).fetchone() is not None

    def record_automation_decision(self, thesis_id: int, decided_at: datetime, decision: str,
                                   reasons: list[str], intent_id: int | None = None) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO automation_decisions(thesis_id, decided_at, decision, reasons_json, intent_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (thesis_id, isoformat(decided_at), decision, json.dumps(reasons), intent_id),
            )

    def sync_managed_positions(self, observed_at: datetime, max_hold_seconds: int) -> int:
        created = 0
        with self.connect() as connection:
            filled_entries = connection.execute(
                """SELECT i.id, i.symbol, i.side, b.filled_qty, b.filled_avg_price, b.filled_at
                   FROM order_intents i JOIN broker_orders b ON b.intent_id=i.id
                   LEFT JOIN managed_paper_positions p ON p.entry_intent_id=i.id
                   WHERE i.intent_kind='entry' AND i.approved_by='phase4-policy'
                   AND b.status IN ('filled','canceled','expired','rejected') AND b.filled_qty>0
                   AND p.id IS NULL"""
            ).fetchall()
            for row in filled_entries:
                opened = parse_timestamp(row["filled_at"]) or observed_at
                due = datetime.fromtimestamp(opened.timestamp() + max_hold_seconds, tz=opened.tzinfo)
                connection.execute(
                    """INSERT INTO managed_paper_positions(entry_intent_id, symbol, side, quantity, entry_price,
                       opened_at, exit_due_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (row["id"], row["symbol"], row["side"], float(row["filled_qty"] or 0),
                     float(row["filled_avg_price"] or 0), isoformat(opened), isoformat(due)),
                )
                created += 1
            from decimal import Decimal
            for position in connection.execute("SELECT * FROM managed_paper_positions").fetchall():
                exits = connection.execute(
                    """SELECT i.status AS intent_status,i.approved_at,b.status,b.filled_qty,b.filled_at
                       FROM order_intents i LEFT JOIN broker_orders b ON b.intent_id=i.id
                       WHERE i.intent_kind='exit' AND i.parent_position_id=?""", (position["id"],)
                ).fetchall()
                if not exits:
                    continue
                filled = sum((Decimal(str(row["filled_qty"] or 0)) for row in exits), Decimal(0))
                remaining = Decimal(str(position["quantity"])) - filled
                if remaining < Decimal('-0.000000001'):
                    raise ValueError("managed exits exceed the owned entry quantity")
                pending = any(
                    (row["status"] is not None and row["status"] not in ('filled','canceled','expired','rejected'))
                    or (row["status"] is None and row["approved_at"] is not None and row["intent_status"] not in ('rejected','canceled'))
                    for row in exits
                )
                status = 'exit_pending' if pending else ('closed' if remaining <= Decimal('0.000000001') else 'open')
                closed_at = (max((row["filled_at"] for row in exits if row["filled_at"]), default=isoformat(observed_at))
                             if status == 'closed' else None)
                connection.execute("UPDATE managed_paper_positions SET status=?,closed_at=? WHERE id=?",
                                   (status, closed_at, position["id"]))
        return created

    def due_managed_positions(self, now: datetime) -> list[dict]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT * FROM managed_paper_positions WHERE status='open' AND exit_due_at<=?", (isoformat(now),)
            )]

    def managed_positions_for_monitor(self) -> list[dict]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT * FROM managed_paper_positions WHERE status='open' ORDER BY id"
            )]

    def position_catalyst_exhausted(self, entry_intent_id: int) -> bool:
        with self.connect() as connection:
            row = connection.execute(
                """SELECT 1 FROM order_intents i JOIN research_theses t ON t.id=i.thesis_id
                   JOIN reaction_assessments a ON a.event_id=t.event_id AND a.symbol=i.symbol
                   WHERE i.id=? AND a.status='move_exhausted' LIMIT 1""", (entry_intent_id,),
            ).fetchone()
            return row is not None

    def create_exit_intent(self, position: dict, created_at: datetime) -> int:
        side = "sell" if position["side"] == "buy" else "buy"
        notional = max(0.01, float(position["quantity"]) * float(position["entry_price"]))
        with self.connect() as connection:
            previous = connection.execute(
                """SELECT i.id,b.status AS broker_status FROM order_intents i
                   LEFT JOIN broker_orders b ON b.intent_id=i.id
                   WHERE i.intent_kind='exit' AND i.parent_position_id=? ORDER BY i.id""", (position["id"],)
            ).fetchall()
            if previous and previous[-1]["broker_status"] not in ('filled','canceled','expired','rejected'):
                return int(previous[-1]["id"])
            attempt = len(previous)
            key_material = f"phase4-exit:{position['id']}" + (f":{attempt}" if attempt else "")
            key = hashlib.sha256(key_material.encode()).hexdigest()[:32]
            connection.execute(
                """INSERT OR IGNORE INTO order_intents(idempotency_key, thesis_id, symbol, side, notional,
                   created_at, expires_at, status, intent_kind, parent_position_id)
                   SELECT ?, i.thesis_id, ?, ?, ?, ?, ?, 'draft', 'exit', ? FROM order_intents i WHERE i.id=?""",
                (key, position["symbol"], side, notional, isoformat(created_at),
                 isoformat(datetime.fromtimestamp(created_at.timestamp() + 300, tz=created_at.tzinfo)),
                 position["id"], position["entry_intent_id"]),
            )
            row = connection.execute("SELECT id FROM order_intents WHERE idempotency_key=?", (key,)).fetchone()
            return int(row["id"])

    def mark_position_exit_pending(self, position_id: int, exit_intent_id: int, reason: str | None = None) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE managed_paper_positions SET status='exit_pending', exit_intent_id=?, exit_reason=? WHERE id=?",
                (exit_intent_id, reason, position_id),
            )

    def record_automation_run(self, started_at: datetime, status: str, entries: int, exits: int,
                              rejected: int, details: dict) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO automation_runs(started_at, completed_at, status, entries_submitted,
                   exits_submitted, decisions_rejected, details_json) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (isoformat(started_at), isoformat(utc_now()), status, entries, exits, rejected,
                 json.dumps(details, sort_keys=True)),
            )

    def replay_dataset(self, as_of: datetime) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT t.event_id, t.label, t.symbol, t.created_at AS thesis_created_at,
                   v.retrieved_at, v.published_at, v.expected_release_at
                   FROM research_theses t JOIN events e ON e.id=t.event_id
                   JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                   WHERE t.label IN ('LONG_CANDIDATE','SHORT_CANDIDATE')
                   AND t.created_at<=? AND v.retrieved_at<=? ORDER BY t.event_id, t.symbol""",
                (isoformat(as_of), isoformat(as_of)),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["reactions"] = [dict(reaction) for reaction in connection.execute(
                    """SELECT horizon_seconds, observed_at, price FROM market_reactions
                       WHERE event_id=? AND symbol=? AND observed_at<=? ORDER BY horizon_seconds""",
                    (row["event_id"], row["symbol"], isoformat(as_of)),
                )]
                result.append(item)
            return result

    def store_replay(self, manifest_hash: str, as_of: datetime, config: dict, dataset_hash: str,
                     results: list[dict]) -> int:
        supported = sum(item["status"] == "supported" for item in results)
        unsupported = len(results) - supported
        status = "complete" if supported else "unsupported"
        with self.connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO replay_runs(manifest_hash, created_at, as_of, config_json, dataset_hash,
                   status, supported_events, unsupported_events) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (manifest_hash, isoformat(utc_now()), isoformat(as_of), json.dumps(config, sort_keys=True),
                 dataset_hash, status, supported, unsupported),
            )
            run_id = int(connection.execute(
                "SELECT id FROM replay_runs WHERE manifest_hash=?", (manifest_hash,),
            ).fetchone()[0])
            for item in results:
                connection.execute(
                    """INSERT OR REPLACE INTO replay_results(run_id, event_id, symbol, label,
                       entry_horizon_seconds, exit_horizon_seconds, entry_price, exit_price, gross_return,
                       net_return, status, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (run_id, item["event_id"], item["symbol"], item["label"], item.get("entry_horizon_seconds"),
                     item["exit_horizon_seconds"], item.get("entry_price"), item.get("exit_price"),
                     item.get("gross_return"), item.get("net_return"), item["status"], item.get("reason")),
                )
            return run_id

    def reconcile_broker_state(self, account: dict, positions: list[dict], orders: list[dict], observed_at: datetime,
                               open_orders: list[dict] | None = None) -> dict:
        from .paper_trial import update_trial_order
        started = utc_now()
        broker_order_ids = {str(order.get("id")) for order in orders if order.get("id")}
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO broker_snapshots(captured_at, kind, external_id, payload_json) VALUES (?, 'account', ?, ?)",
                (isoformat(observed_at), account.get("id"), json.dumps(account, sort_keys=True)),
            )
            for position in positions:
                connection.execute(
                    "INSERT INTO broker_snapshots(captured_at, kind, external_id, payload_json) VALUES (?, 'position', ?, ?)",
                    (isoformat(observed_at), position.get("asset_id") or position.get("symbol"), json.dumps(position, sort_keys=True)),
                )
            for order in orders:
                connection.execute(
                    "INSERT INTO broker_snapshots(captured_at, kind, external_id, payload_json) VALUES (?, 'order', ?, ?)",
                    (isoformat(observed_at), order.get("id"), json.dumps(order, sort_keys=True)),
                )
                local = connection.execute(
                    "SELECT intent_id FROM broker_orders WHERE broker_order_id=?", (order.get("id"),),
                ).fetchone()
                if not local and order.get("client_order_id"):
                    approved = connection.execute(
                        "SELECT id,symbol,side FROM order_intents WHERE idempotency_key=? AND approved_at IS NOT NULL",
                        (order["client_order_id"],),
                    ).fetchone()
                    if approved:
                        import math
                        if order.get("symbol") != approved["symbol"] or order.get("side") != approved["side"]:
                            raise ValueError("recovered broker order does not match approved intent")
                        for field in ("filled_qty", "filled_avg_price"):
                            value = order.get(field)
                            if value is not None and (not math.isfinite(float(value)) or float(value) < 0):
                                raise ValueError("recovered broker order has invalid fill data")
                        existing = connection.execute("SELECT broker_order_id FROM broker_orders WHERE intent_id=?", (approved["id"],)).fetchone()
                        if existing:
                            raise ValueError("approved intent already has a different broker order")
                        self._record_broker_order(connection, int(approved["id"]), order, observed_at)
                        connection.execute("UPDATE order_intents SET status='submitted' WHERE id=?", (approved["id"],))
                        local = {"intent_id": approved["id"]}
                if local:
                    self._update_broker_order(connection, int(local["intent_id"]), order, observed_at)
                update_trial_order(connection, order, observed_at)
            local_open = connection.execute(
                """SELECT broker_order_id FROM broker_orders
                   WHERE status NOT IN ('filled','canceled','expired','rejected')"""
            ).fetchall()
            trial_open = connection.execute("SELECT broker_order_id FROM paper_trial_orders WHERE broker_order_id IS NOT NULL AND status NOT IN ('filled','canceled','expired','rejected','local_expired')").fetchall()
            missing = [row["broker_order_id"] for row in list(local_open)+list(trial_open) if row["broker_order_id"] not in broker_order_ids]
            known_ids = {row["broker_order_id"] for row in connection.execute("SELECT broker_order_id FROM broker_orders")}
            known_ids.update(row[0] for row in connection.execute('SELECT broker_order_id FROM paper_trial_orders WHERE broker_order_id IS NOT NULL'))
            unexpected_open = [str(order.get("id")) for order in (open_orders or [])
                               if order.get("id") and str(order.get("id")) not in known_ids]
            expected_qty: dict[str, float] = {}
            for row in connection.execute(
                """SELECT i.symbol,i.side,b.filled_qty FROM broker_orders b JOIN order_intents i ON i.id=b.intent_id
                   WHERE b.filled_qty>0
                   UNION ALL SELECT symbol,side,filled_qty FROM paper_trial_orders WHERE filled_qty>0"""
            ):
                quantity = float(row["filled_qty"] or 0) * (1 if row["side"] == "buy" else -1)
                expected_qty[row["symbol"]] = expected_qty.get(row["symbol"], 0) + quantity
            actual_qty = {str(position.get("symbol")): float(position.get("qty") or 0) for position in positions}
            position_mismatches = []
            for symbol in sorted(set(expected_qty) | set(actual_qty)):
                if abs(expected_qty.get(symbol, 0) - actual_qty.get(symbol, 0)) > 1e-6:
                    position_mismatches.append({"symbol": symbol, "expected": expected_qty.get(symbol, 0),
                                                "actual": actual_qty.get(symbol, 0)})
            mismatch_count = len(missing) + len(unexpected_open) + len(position_mismatches)
            status = "mismatch" if mismatch_count else "ok"
            details = {"missing_broker_orders": missing, "unexpected_open_orders": unexpected_open,
                       "position_mismatches": position_mismatches, "positions": len(positions), "orders": len(orders),
                       "equity": account.get("equity"), "cash": account.get("cash")}
            connection.execute(
                "INSERT INTO reconciliation_runs(started_at, completed_at, status, mismatch_count, details_json) VALUES (?, ?, ?, ?, ?)",
                (isoformat(started), isoformat(utc_now()), status, mismatch_count, json.dumps(details, sort_keys=True)),
            )
            if mismatch_count:
                connection.execute(
                    """INSERT INTO execution_control(id, frozen, reason, updated_at) VALUES (1, 1, ?, ?)
                       ON CONFLICT(id) DO UPDATE SET frozen=1, reason=excluded.reason, updated_at=excluded.updated_at""",
                    ("broker reconciliation mismatch", isoformat(utc_now())),
                )
            else:
                connection.execute(
                    """UPDATE execution_control SET frozen=0, reason='broker reconciliation restored', updated_at=?
                       WHERE id=1 AND frozen=1 AND reason='broker reconciliation mismatch'""",
                    (isoformat(utc_now()),),
                )
        return {"status": status, **details}

    @staticmethod
    def _update_broker_order(connection, intent_id: int, order: dict, observed_at: datetime) -> None:
        status = str(order.get("status", ""))
        connection.execute(
            """UPDATE broker_orders SET status=?, filled_at=?, filled_qty=?, filled_avg_price=?, raw_json=?,
               last_seen_at=? WHERE broker_order_id=?""",
            (status, order.get("filled_at"), order.get("filled_qty"), order.get("filled_avg_price"),
             json.dumps(order, sort_keys=True), isoformat(observed_at), order.get("id")),
        )
        mapped = {"partially_filled": "partially_filled", "filled": "filled", "canceled": "canceled",
                  "expired": "canceled", "rejected": "error"}.get(status)
        if mapped:
            connection.execute("UPDATE order_intents SET status=? WHERE id=?", (mapped, intent_id))

    def start_ingestion(self, provider: str, started_at: datetime) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO ingestion_runs(provider, started_at, status) VALUES (?, ?, 'running')",
                (provider, isoformat(started_at)),
            )
            return int(cursor.lastrowid)

    def finish_ingestion(self, run_id: int, status: str, seen: int, created: int, error: str | None = None, *, search_kind: str | None = None) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE ingestion_runs SET completed_at=?, status=?, records_seen=?, records_created=?, error=?, search_kind=? WHERE id=?",
                (isoformat(utc_now()), status, seen, created, error, search_kind, run_id),
            )

    def store_record(self, record: SourceRecord, event: Event, horizons: tuple[int, ...]) -> tuple[int, bool, bool]:
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO sources(name, authority, created_at, metadata_json) VALUES (?, ?, ?, ?)
                   ON CONFLICT(name) DO UPDATE SET authority=excluded.authority, metadata_json=excluded.metadata_json""",
                (record.provider, record.authority.value, isoformat(record.retrieved_at),
                 json.dumps(record.source_metadata, sort_keys=True)),
            )
            source_id = int(connection.execute("SELECT id FROM sources WHERE name=?", (record.provider,)).fetchone()[0])
            raw_hash = hashlib.sha256(record.raw_content).hexdigest()
            connection.execute(
                "INSERT OR IGNORE INTO raw_objects(source_id, content_hash, retrieved_at, content) VALUES (?, ?, ?, ?)",
                (source_id, raw_hash, isoformat(record.retrieved_at), record.raw_content),
            )
            row = connection.execute("SELECT id, latest_version FROM events WHERE fingerprint=?", (event.fingerprint,)).fetchone()
            created = row is None
            if created:
                cursor = connection.execute(
                    "INSERT INTO events(fingerprint, provider, external_id, canonical_url, first_retrieved_at) VALUES (?, ?, ?, ?, ?)",
                    (event.fingerprint, event.provider, event.external_id, event.canonical_url, isoformat(event.retrieved_at)),
                )
                event_id, latest = int(cursor.lastrowid), 0
            else:
                event_id, latest = int(row["id"]), int(row["latest_version"])
            existing = connection.execute(
                "SELECT version FROM event_versions WHERE event_id=? AND content_hash=?", (event_id, event.content_hash)
            ).fetchone()
            if existing:
                return event_id, created, False
            version = latest + 1
            connection.execute(
                """INSERT INTO event_versions(event_id, version, title, summary, published_at, provider_time,
                   retrieved_at, analysis_started_at, analysis_completed_at, content_hash, authority, category,
                   timing, expected_release_at, update_of_external_id, source_metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event_id, version, event.title, event.summary,
                    isoformat(event.published_at) if event.published_at else None,
                    isoformat(event.provider_time) if event.provider_time else None,
                    isoformat(event.retrieved_at), isoformat(event.analysis_started_at),
                    isoformat(event.analysis_completed_at), event.content_hash, event.authority.value,
                    event.category, event.timing.value,
                    isoformat(event.expected_release_at) if event.expected_release_at else None,
                    event.update_of_external_id or (event.external_id if not created else None),
                    json.dumps(event.source_metadata, sort_keys=True),
                ),
            )
            connection.execute("UPDATE events SET latest_version=? WHERE id=?", (version, event_id))
            for exposure in event.exposures:
                connection.execute(
                    "INSERT INTO event_exposures(event_id, version, category, symbol, rationale) VALUES (?, ?, ?, ?, ?)",
                    (event_id, version, exposure.category, exposure.symbol, exposure.rationale),
                )
                if created:
                    base = event.published_at or event.provider_time or event.retrieved_at
                    for horizon in horizons:
                        due = event.retrieved_at if horizon == -1 else datetime.fromtimestamp(base.timestamp() + horizon, tz=base.tzinfo)
                        connection.execute(
                            "INSERT OR IGNORE INTO reaction_schedule(event_id, symbol, horizon_seconds, due_at) VALUES (?, ?, ?, ?)",
                            (event_id, exposure.symbol, horizon, isoformat(due)),
                        )
            if created:
                connection.execute(
                    "INSERT INTO predictions(event_id, created_at, as_of, label, rationale) VALUES (?, ?, ?, ?, ?)",
                    (event_id, isoformat(event.analysis_completed_at), isoformat(event.analysis_completed_at), DecisionLabel.NO_ACTION.value,
                     "Phase 1 records events and reactions but does not generate trading decisions."),
                )
            return event_id, created, True

    def store_impact_and_cluster(self, event_id: int, event: Event, estimate: ImpactEstimate, replace: bool = False) -> int:
        category = str(estimate.factors.get("categories", "unmapped")).split(",")[0]
        reference_time = event.published_at or event.provider_time or event.retrieved_at
        with self.connect() as connection:
            existing_impact = connection.execute(
                "SELECT method_version FROM impact_estimates WHERE event_id=?", (event_id,)
            ).fetchone()
            should_write = existing_impact is None or replace or existing_impact["method_version"] != estimate.method_version
            if should_write:
                connection.execute(
                """INSERT INTO impact_estimates(event_id, estimated_at, score, band, direction,
                   expected_abs_move_low, expected_abs_move_high, horizon_seconds, confidence,
                   method_version, factors_json, rationale)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(event_id) DO UPDATE SET estimated_at=excluded.estimated_at,
                   score=excluded.score, band=excluded.band, direction=excluded.direction,
                   expected_abs_move_low=excluded.expected_abs_move_low,
                   expected_abs_move_high=excluded.expected_abs_move_high,
                   horizon_seconds=excluded.horizon_seconds, confidence=excluded.confidence,
                   method_version=excluded.method_version, factors_json=excluded.factors_json,
                   rationale=excluded.rationale""",
                (
                    event_id, isoformat(event.analysis_completed_at), estimate.score, estimate.band,
                    estimate.direction, estimate.expected_abs_move_low, estimate.expected_abs_move_high,
                    estimate.horizon_seconds, estimate.confidence, estimate.method_version,
                    json.dumps(estimate.factors, sort_keys=True), estimate.rationale,
                    ),
                )
            existing = connection.execute(
                "SELECT cluster_id FROM event_cluster_members WHERE event_id=?", (event_id,)
            ).fetchone()
            if existing:
                return int(existing["cluster_id"])

            candidates = connection.execute(
                """SELECT c.id, c.representative_title, c.last_seen_at
                   FROM event_clusters c WHERE c.category=? ORDER BY c.last_seen_at DESC LIMIT 100""",
                (category,),
            ).fetchall()
            best_id = None
            best_similarity = 0.0
            for candidate in candidates:
                last_seen = parse_timestamp(candidate["last_seen_at"])
                if last_seen is None or abs((reference_time - last_seen).total_seconds()) > 21600:
                    continue
                similarity = title_similarity(event.title, candidate["representative_title"])
                if similarity > best_similarity:
                    best_id, best_similarity = int(candidate["id"]), similarity
            if best_id is None or best_similarity < 0.45:
                cursor = connection.execute(
                    "INSERT INTO event_clusters(representative_title, category, first_seen_at, last_seen_at) VALUES (?, ?, ?, ?)",
                    (event.title, category, isoformat(reference_time), isoformat(reference_time)),
                )
                best_id, best_similarity = int(cursor.lastrowid), 1.0
            else:
                connection.execute("UPDATE event_clusters SET last_seen_at=? WHERE id=?", (isoformat(reference_time), best_id))
            connection.execute(
                "INSERT INTO event_cluster_members(cluster_id, event_id, similarity) VALUES (?, ?, ?)",
                (best_id, event_id, best_similarity),
            )
            return best_id

    def store_theses(self, event_id: int, event_version: int, created_at: datetime,
                     theses: tuple[ResearchThesis, ...]) -> int:
        with self.connect() as connection:
            written = 0
            for thesis in theses:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO research_theses(event_id, event_version, created_at, label, symbol,
                       category, confidence, horizon_seconds, expires_at, causal_mechanism, evidence_json,
                       counterarguments_json, gate_reasons_json, classifier_version, prompt_version,
                       signal_type,direction,relationship_type,expected_move_low,expected_move_high,remaining_move_score)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (event_id, event_version, isoformat(created_at), thesis.label.value, thesis.symbol,
                     thesis.category, thesis.confidence, thesis.horizon_seconds, isoformat(thesis.expires_at),
                     thesis.causal_mechanism, json.dumps(thesis.evidence), json.dumps(thesis.counterarguments),
                     json.dumps(thesis.gate_reasons), thesis.classifier_version, thesis.prompt_version,
                     thesis.signal_type, thesis.direction, thesis.relationship_type, thesis.expected_move_low,
                     thesis.expected_move_high, thesis.remaining_move_score),
                )
                if cursor.rowcount > 0:
                    written += 1
                    rationale = thesis.causal_mechanism
                    if thesis.gate_reasons:
                        rationale += " Reasons: " + "; ".join(thesis.gate_reasons)
                    connection.execute(
                        """INSERT INTO predictions(event_id, symbol, created_at, as_of, label, horizon_seconds,
                           confidence, rationale) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (event_id, thesis.symbol, isoformat(created_at), isoformat(created_at), thesis.label.value,
                         thesis.horizon_seconds, thesis.confidence, rationale),
                    )
            return written

    def event_version(self, event_id: int) -> int:
        with self.connect() as connection:
            row = connection.execute("SELECT latest_version FROM events WHERE id=?", (event_id,)).fetchone()
            if row is None:
                raise KeyError(f"unknown event {event_id}")
            return int(row["latest_version"])

    def reaction_context(self, event_id: int) -> tuple[dict, ...]:
        with self.connect() as connection:
            return tuple(dict(row) for row in connection.execute(
                """SELECT r.symbol, r.horizon_seconds, r.observed_at, r.price,
                   CASE WHEN b.price IS NOT NULL AND b.price != 0 THEN r.price / b.price - 1 ELSE NULL END AS return_from_detection
                   FROM market_reactions r LEFT JOIN market_reactions b
                   ON b.event_id=r.event_id AND b.symbol=r.symbol AND b.horizon_seconds=-1
                   WHERE r.event_id=? ORDER BY r.symbol, r.horizon_seconds""", (event_id,)
            ))

    def impact_range(self, event_id: int) -> tuple[float, float]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT expected_abs_move_low, expected_abs_move_high FROM impact_estimates WHERE event_id=?",
                (event_id,),
            ).fetchone()
            if row is None:
                return 0.0, 0.0
            return float(row[0]), float(row[1])

    def store_reaction_assessment(self, event_id: int, assessed_at: datetime, assessment) -> None:
        low, high = self.impact_range(event_id)
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO reaction_assessments(event_id, symbol, assessed_at, status, observed_return,
                   expected_move_low, expected_move_high, remaining_edge, rationale)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(event_id, symbol) DO UPDATE SET assessed_at=excluded.assessed_at,
                   status=excluded.status, observed_return=excluded.observed_return,
                   expected_move_low=excluded.expected_move_low, expected_move_high=excluded.expected_move_high,
                   remaining_edge=excluded.remaining_edge, rationale=excluded.rationale""",
                (event_id, assessment.symbol, isoformat(assessed_at), assessment.status,
                 assessment.observed_return, low, high, assessment.remaining_edge, assessment.rationale),
            )

    def store_liquidity(self, event_id: int, symbol: str, requested_at: datetime, observed_at: datetime,
                        bid: float, ask: float, provider: str) -> None:
        midpoint = (bid + ask) / 2
        spread_bps = (ask - bid) / midpoint * 10000
        with self.connect() as connection:
            connection.execute(
                """INSERT OR REPLACE INTO liquidity_snapshots(event_id, symbol, requested_at, observed_at,
                   bid, ask, midpoint, spread_bps, provider, status, error)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ok', NULL)""",
                (event_id, symbol, isoformat(requested_at), isoformat(observed_at), bid, ask, midpoint, spread_bps, provider),
            )

    def fail_liquidity(self, event_id: int, symbol: str, requested_at: datetime, error: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT OR REPLACE INTO liquidity_snapshots(event_id, symbol, requested_at, observed_at,
                   bid, ask, midpoint, spread_bps, provider, status, error)
                   VALUES (?, ?, ?, ?, 0, 0, 0, 0, '', 'failed', ?)""",
                (event_id, symbol, isoformat(requested_at), isoformat(requested_at), error[:1000]),
            )

    def liquidity_context(self, event_id: int) -> tuple[dict, ...]:
        with self.connect() as connection:
            return tuple(dict(row) for row in connection.execute(
                """SELECT symbol, observed_at, bid, ask, midpoint, spread_bps, provider, status, error
                   FROM liquidity_snapshots WHERE event_id=? ORDER BY symbol""", (event_id,)
            ))

    def store_classification_run(self, event_id: int, event_version: int, classifier_version: str,
                                 started_at: datetime, completed_at: datetime, status: str,
                                 usage: dict[str, int]) -> None:
        latency_ms = max(0, round((completed_at - started_at).total_seconds() * 1000))
        with self.connect() as connection:
            connection.execute(
                """INSERT OR REPLACE INTO classification_runs(event_id, event_version, classifier_version,
                   started_at, completed_at, latency_ms, status, input_tokens, output_tokens, total_tokens)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (event_id, event_version, classifier_version, isoformat(started_at), isoformat(completed_at),
                 latency_ms, status, usage.get("input_tokens"), usage.get("output_tokens"), usage.get("total_tokens")),
            )

    def unclassified_events(self, classifier_version: str, limit: int = 500) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT e.id, e.fingerprint, e.provider, e.external_id, e.canonical_url, e.latest_version,
                   v.title, v.summary, v.published_at, v.provider_time, v.retrieved_at,
                   v.analysis_started_at, v.analysis_completed_at, v.content_hash, v.authority,
                   v.category, v.timing, v.expected_release_at, v.update_of_external_id, v.source_metadata_json,
                   i.score AS impact_score
                   FROM events e JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                   JOIN impact_estimates i ON i.event_id=e.id
                   LEFT JOIN classification_runs c ON c.event_id=e.id AND c.event_version=e.latest_version
                   AND c.classifier_version=? WHERE c.id IS NULL ORDER BY v.retrieved_at DESC LIMIT ?""",
                (classifier_version, limit),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["exposures"] = [dict(exposure) for exposure in connection.execute(
                    """SELECT category, symbol, rationale FROM event_exposures
                       WHERE event_id=? AND version=? ORDER BY category, symbol""",
                    (row["id"], row["latest_version"]),
                )]
                result.append(item)
            return result

    def due_reaction_count(self, now: datetime) -> int:
        """Count the whole due queue independently of the processing batch size."""
        with self.connect() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM reaction_schedule WHERE status='pending' AND due_at<=?",
                (isoformat(now),),
            ).fetchone()[0]

    def due_reactions(self, now: datetime, limit: int = 100) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(connection.execute(
                "SELECT * FROM reaction_schedule WHERE status='pending' AND due_at<=? ORDER BY due_at LIMIT ?",
                (isoformat(now), limit),
            ))

    def store_reaction(self, schedule_id: int, event_id: int, symbol: str, horizon: int, requested_at: datetime,
                       observed_at: datetime, price: float, provider: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """INSERT OR REPLACE INTO market_reactions(event_id, symbol, horizon_seconds, requested_at, observed_at, price, provider)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (event_id, symbol, horizon, isoformat(requested_at), isoformat(observed_at), price, provider),
            )
            connection.execute("UPDATE reaction_schedule SET status='complete', attempts=attempts+1, last_error=NULL WHERE id=?", (schedule_id,))

    def fail_reaction(self, schedule_id: int, error: str, permanent: bool = False) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE reaction_schedule SET status=?, attempts=attempts+1, last_error=? WHERE id=?",
                ("failed" if permanent else "pending", error[:1000], schedule_id),
            )

    def benchmark_evaluation(self, benchmark: str = "SPY", cost_bps: float = 10,
                             materiality_bps: float = 5) -> dict:
        """Read-only event study using exactly paired stored observations."""
        # Validate policy even when there are no observations.
        evaluate_relative_return("LONG_CANDIDATE", 1, 1, 1, 1, cost_bps, materiality_bps)
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT p.id,p.symbol,p.label,b.price AS baseline,o.price AS outcome,
                          bb.price AS benchmark_baseline,bo.price AS benchmark_outcome
                   FROM predictions p
                   JOIN market_reactions b ON b.event_id=p.event_id AND b.symbol=p.symbol
                        AND b.horizon_seconds=-1 AND b.observed_at>=p.as_of
                   JOIN market_reactions o ON o.event_id=p.event_id AND o.symbol=p.symbol
                        AND o.horizon_seconds=p.horizon_seconds AND o.observed_at>b.observed_at
                   LEFT JOIN market_reactions bb ON bb.event_id=p.event_id AND bb.symbol=?
                        AND bb.horizon_seconds=-1 AND bb.observed_at=b.observed_at
                   LEFT JOIN market_reactions bo ON bo.event_id=p.event_id AND bo.symbol=?
                        AND bo.horizon_seconds=p.horizon_seconds AND bo.observed_at=o.observed_at
                   WHERE p.label IN ('LONG_CANDIDATE','SHORT_CANDIDATE') AND p.horizon_seconds>0""",
                (benchmark, benchmark),
            ).fetchall()
        outcomes = []
        for row in rows:
            if row['benchmark_baseline'] is None or row['benchmark_outcome'] is None:
                continue
            outcomes.append({"prediction_id": row['id'], "symbol": row['symbol'],
                **evaluate_relative_return(row['label'], row['baseline'], row['outcome'],
                    row['benchmark_baseline'], row['benchmark_outcome'], cost_bps, materiality_bps)})
        return {"benchmark": benchmark, "round_trip_cost_bps": cost_bps,
                "materiality_bps": materiality_bps, "paired_predictions": len(outcomes),
                "missing_benchmark_pairs": len(rows) - len(outcomes),
                "mean_net_excess_return": (sum(x['net_excess_return'] for x in outcomes) / len(outcomes)
                                           if outcomes else None),
                "interpretation": "Event study; overlapping forecasts are not portfolio returns.",
                "outcomes": outcomes}

    def refresh_prediction_outcomes(self, evaluated_at: datetime) -> int:
        """Persist scores only when the exact declared horizon is available after the forecast."""
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT p.id AS prediction_id,p.label,p.confidence,b.price AS baseline_price,
                          o.price AS outcome_price,b.observed_at AS baseline_observed_at,
                          o.observed_at AS outcome_observed_at,i.expected_abs_move_low,i.expected_abs_move_high
                   FROM predictions p
                   JOIN market_reactions b ON b.event_id=p.event_id AND b.symbol=p.symbol
                                            AND b.horizon_seconds=-1
                   JOIN market_reactions o ON o.event_id=p.event_id AND o.symbol=p.symbol
                                            AND o.horizon_seconds=p.horizon_seconds
                   JOIN impact_estimates i ON i.event_id=p.event_id
                   LEFT JOIN prediction_outcomes x ON x.prediction_id=p.id
                   WHERE x.prediction_id IS NULL AND p.label IN ('LONG_CANDIDATE','SHORT_CANDIDATE')
                     AND p.confidence IS NOT NULL AND p.horizon_seconds>0 AND p.as_of<=o.observed_at AND o.observed_at>b.observed_at"""
            ).fetchall()
            for row in rows:
                outcome = evaluate_directional_prediction(
                    row["label"], float(row["confidence"]), float(row["baseline_price"]),
                    float(row["outcome_price"]), float(row["expected_abs_move_low"]),
                    float(row["expected_abs_move_high"]),
                )
                connection.execute(
                    """INSERT INTO prediction_outcomes(prediction_id,evaluated_at,actual_return,
                       direction_correct,brier_score,magnitude_error,baseline_observed_at,outcome_observed_at)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (row["prediction_id"], isoformat(evaluated_at), outcome.actual_return,
                     int(outcome.direction_correct), outcome.brier_score, outcome.magnitude_error,
                     row["baseline_observed_at"], row["outcome_observed_at"]),
                )
            return len(rows)

    def refresh_reaction_features(self, calculated_at: datetime) -> int:
        written = 0
        with self.connect() as connection:
            events = connection.execute(
                """SELECT e.id,v.published_at,v.provider_time,v.retrieved_at,
                          i.expected_abs_move_high,i.horizon_seconds
                   FROM events e JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                   JOIN impact_estimates i ON i.event_id=e.id
                   WHERE EXISTS (
                       SELECT 1 FROM market_reactions r
                       LEFT JOIN reaction_features f ON f.event_id=r.event_id AND f.symbol=r.symbol
                       WHERE r.event_id=e.id AND (f.event_id IS NULL OR r.observed_at>f.calculated_at)
                   )"""
            ).fetchall()
            for event in events:
                rows = [dict(row) for row in connection.execute(
                    """SELECT r.symbol,r.horizon_seconds,r.price,
                              CASE WHEN b.price IS NOT NULL AND b.price!=0 THEN r.price/b.price-1 END AS return_from_detection
                       FROM market_reactions r LEFT JOIN market_reactions b
                       ON b.event_id=r.event_id AND b.symbol=r.symbol AND b.horizon_seconds=-1
                       WHERE r.event_id=? ORDER BY r.symbol,r.horizon_seconds""", (event["id"],)
                )]
                by_symbol: dict[str, list[dict]] = {}
                for row in rows:
                    by_symbol.setdefault(row["symbol"], []).append(row)
                benchmark = by_symbol.get("SPY", [])
                reference = parse_timestamp(event["published_at"]) or parse_timestamp(event["provider_time"]) \
                    or parse_timestamp(event["retrieved_at"])
                age = max(0.0, (calculated_at - reference).total_seconds()) if reference else 0.0
                for symbol, observations in by_symbol.items():
                    features = reaction_features(observations, float(event["expected_abs_move_high"]), age,
                                                 int(event["horizon_seconds"]),
                                                 benchmark if symbol != "SPY" else ())
                    connection.execute(
                        """INSERT OR REPLACE INTO reaction_features(event_id,symbol,calculated_at,
                           initial_reaction_pct,market_adjusted_reaction_pct,abnormal_volume,
                           realized_volatility_change,reaction_speed,move_exhaustion_score,
                           remaining_move_score,signal_decay,expected_holding_period,state)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (event["id"], symbol, isoformat(calculated_at), features.initial_reaction_pct,
                         features.market_adjusted_reaction_pct, features.abnormal_volume,
                         features.realized_volatility_change, features.reaction_speed,
                         features.move_exhaustion_score, features.remaining_move_score,
                         features.signal_decay, features.expected_holding_period, features.state),
                    )
                    written += 1
        return written

    def refresh_decision_analytics(self, reconstructed_at: datetime,
                                   proposed_notional: float = 1000.0,
                                   full_rebuild: bool = False) -> dict[str, int]:
        """Reconstruct thesis decisions and record near-misses without creating orders."""
        authority_scores = {"primary_official": 0.95, "official_aggregate": 0.85, "secondary_news": 0.65}
        traces = shadows = 0
        with self.connect() as connection:
            rebuild_filter = "" if full_rebuild else \
                "WHERE NOT EXISTS (SELECT 1 FROM decision_traces d WHERE d.thesis_id=t.id)"
            thesis_rows = connection.execute(
                f"""SELECT t.*,e.provider,e.canonical_url,v.title,v.summary,v.published_at,v.provider_time,
                          v.retrieved_at,v.authority,v.timing,i.score AS impact_score,
                          i.expected_abs_move_low,i.expected_abs_move_high,a.decision AS automation_decision,
                          a.reasons_json AS automation_reasons
                   FROM research_theses t JOIN events e ON e.id=t.event_id
                   JOIN event_versions v ON v.event_id=t.event_id AND v.version=t.event_version
                   JOIN impact_estimates i ON i.event_id=t.event_id
                   LEFT JOIN automation_decisions a ON a.thesis_id=t.id {rebuild_filter} ORDER BY t.id"""
            ).fetchall()
            impacts: dict[int, list[dict]] = {}
            for row in connection.execute(
                """SELECT event_id,symbol,mechanism,direction,effect_type,confidence,horizon_seconds,
                          causal_chain,evidence_json FROM event_stock_impacts ORDER BY confidence DESC"""
            ):
                impacts.setdefault(int(row["event_id"]), []).append(dict(row))
            exposure_rows: dict[int, list[dict]] = {}
            for row in connection.execute(
                "SELECT event_id,symbol,category,rationale FROM event_exposures ORDER BY event_id,symbol"
            ):
                exposure_rows.setdefault(int(row["event_id"]), []).append(dict(row))
            assessments = {(int(row["event_id"]), row["symbol"]): dict(row) for row in connection.execute(
                "SELECT * FROM reaction_assessments"
            )}
            liquidity = {(int(row["event_id"]), row["symbol"]): dict(row) for row in connection.execute(
                "SELECT * FROM liquidity_snapshots"
            )}

            for thesis in thesis_rows:
                event_id = int(thesis["event_id"])
                candidates = [row for row in impacts.get(event_id, [])
                              if re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", row["symbol"])]
                if thesis["symbol"]:
                    candidates = [row for row in candidates if row["symbol"] == thesis["symbol"]] or candidates
                best = candidates[0] if candidates else None
                symbol = thesis["symbol"] or (best["symbol"] if best else None)
                exposure_categories = {row["category"] for row in exposure_rows.get(event_id, [])}
                explicit = "explicit_company_mention" in exposure_categories
                effect_type = best["effect_type"] if best else None
                category = thesis["category"] or (next(iter(exposure_categories), None))
                signal_type = signal_type_for(category, effect_type, explicit).value
                if thesis["label"] == "LONG_CANDIDATE":
                    direction = "positive"
                elif thesis["label"] == "SHORT_CANDIDATE":
                    direction = "negative"
                else:
                    direction = best["direction"] if best else "uncertain"
                reasons = list(json.loads(thesis["gate_reasons_json"] or "[]"))
                if thesis["automation_reasons"]:
                    reasons.extend(json.loads(thesis["automation_reasons"]))
                normalized = list(dict.fromkeys(normalized_reason(reason) for reason in reasons))
                stage = rejection_stage(reasons[0]) if reasons else None
                reference = parse_timestamp(thesis["published_at"]) or parse_timestamp(thesis["provider_time"]) \
                    or parse_timestamp(thesis["retrieved_at"])
                created = parse_timestamp(thesis["created_at"])
                freshness = max(0.0, (created - reference).total_seconds()) if reference and created else 0.0
                assessment = assessments.get((event_id, symbol)) if symbol else None
                high = float(thesis["expected_abs_move_high"])
                remaining_score = None
                if assessment and assessment["remaining_edge"] is not None and high > 0:
                    remaining_score = max(0.0, min(1.0, float(assessment["remaining_edge"]) / high))
                final_action = thesis["automation_decision"] or (
                    "CANDIDATE" if thesis["label"] != "NO_ACTION" else "NO_ACTION"
                )
                details = {
                    "provider": thesis["provider"], "event": thesis["title"], "symbol": symbol,
                    "causal_mechanism": thesis["causal_mechanism"],
                    "evidence": json.loads(thesis["evidence_json"] or "[]"),
                    "counterarguments": json.loads(thesis["counterarguments_json"] or "[]"),
                    "relationship_type": effect_type, "causal_chain": best["causal_chain"] if best else None,
                    "timing": thesis["timing"], "classifier_version": thesis["classifier_version"],
                }
                cursor = connection.execute(
                    """INSERT OR REPLACE INTO decision_traces(thesis_id,event_id,reconstructed_at,
                       source_credibility,impact_score,mapping_confidence,signal_type,direction,
                       expected_move_low,expected_move_high,freshness_seconds,reaction_status,
                       remaining_move_score,rejection_stage,final_action,reasons_json,details_json)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (thesis["id"], event_id, isoformat(reconstructed_at),
                     authority_scores.get(thesis["authority"], 0.5), thesis["impact_score"],
                     best["confidence"] if best else None, signal_type, direction,
                     thesis["expected_abs_move_low"], thesis["expected_abs_move_high"], freshness,
                     assessment["status"] if assessment else None, remaining_score, stage, final_action,
                     json.dumps(normalized), json.dumps(details, sort_keys=True)),
                )
                traces += int(cursor.rowcount > 0)

                # A shadow requires a sourced directional mapping. It is deliberately
                # separate from order_intents and can never reach broker execution.
                if thesis["label"] == "NO_ACTION" and best and best["direction"] in {"positive", "negative"} \
                        and float(best["confidence"]) >= 0.50 and reasons:
                    quote = liquidity.get((event_id, symbol))
                    shadow = connection.execute(
                        """INSERT OR IGNORE INTO shadow_signals(thesis_id,event_id,symbol,created_at,
                           signal_type,proposed_side,confidence,proposed_notional,proposed_entry,failed_gate)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (thesis["id"], event_id, symbol, thesis["created_at"], signal_type,
                         "buy" if best["direction"] == "positive" else "sell", best["confidence"],
                         proposed_notional, quote["midpoint"] if quote and quote["status"] == "ok" else None,
                         rejection_stage(reasons[0])),
                    )
                    shadows += shadow.rowcount
        return {"traces": traces, "new_shadows": shadows}

    def refresh_shadow_outcomes(self, evaluated_at: datetime) -> int:
        updated = 0
        with self.connect() as connection:
            shadows = connection.execute("SELECT * FROM shadow_signals").fetchall()
            for shadow in shadows:
                prices = connection.execute(
                    """SELECT horizon_seconds,price,observed_at FROM market_reactions
                       WHERE event_id=? AND symbol=? ORDER BY horizon_seconds""",
                    (shadow["event_id"], shadow["symbol"]),
                ).fetchall()
                baseline = next((float(row["price"]) for row in prices if int(row["horizon_seconds"]) == -1), None)
                if baseline is None:
                    continue
                outcomes = {}
                sign = 1 if shadow["proposed_side"] == "buy" else -1
                for row in prices:
                    horizon = int(row["horizon_seconds"])
                    if horizon > 0:
                        outcomes[str(horizon)] = {
                            "raw_return": float(row["price"]) / baseline - 1,
                            "strategy_return": sign * (float(row["price"]) / baseline - 1),
                            "observed_at": row["observed_at"],
                        }
                if outcomes:
                    connection.execute(
                        "UPDATE shadow_signals SET outcomes_json=?,evaluation_status=? WHERE id=?",
                        (json.dumps(outcomes, sort_keys=True), "evaluated", shadow["id"]),
                    )
                    updated += 1
        return updated

    def decision_diagnostics(self) -> dict:
        with self.connect() as connection:
            totals = dict(connection.execute(
                """SELECT COUNT(*) AS total_theses,
                          SUM(final_action='CANDIDATE' OR final_action='SUBMITTED') AS actionable_before_or_after_gates,
                          SUM(final_action='NO_ACTION') AS rejected,
                          AVG(impact_score) AS mean_impact_score,AVG(mapping_confidence) AS mean_mapping_confidence,
                          AVG(freshness_seconds) AS mean_freshness_seconds
                   FROM decision_traces"""
            ).fetchone())
            by_stage = [dict(row) for row in connection.execute(
                """SELECT COALESCE(rejection_stage,'passed_research') AS stage,COUNT(*) AS count,
                          ROUND(100.0*COUNT(*)/(SELECT MAX(1,COUNT(*)) FROM decision_traces),2) AS percentage
                   FROM decision_traces GROUP BY rejection_stage ORDER BY count DESC"""
            )]
            by_reason: dict[str, int] = {}
            for row in connection.execute("SELECT reasons_json FROM decision_traces"):
                for reason in json.loads(row["reasons_json"] or "[]"):
                    by_reason[reason] = by_reason.get(reason, 0) + 1
            distributions = {}
            for name, column, width in (
                ("confidence", "mapping_confidence", 0.1), ("impact", "impact_score", 10),
                ("freshness", "freshness_seconds", 300), ("expected_move", "expected_move_high", 0.005),
            ):
                distributions[name] = [dict(row) for row in connection.execute(
                    f"""SELECT CAST(({column}/?) AS INTEGER)*? AS bucket,COUNT(*) AS count
                        FROM decision_traces WHERE {column} IS NOT NULL GROUP BY bucket ORDER BY bucket""",
                    (width, width),
                )]
            by_type = [dict(row) for row in connection.execute(
                "SELECT signal_type,COUNT(*) AS count FROM decision_traces GROUP BY signal_type ORDER BY count DESC"
            )]
            by_classifier = [dict(row) for row in connection.execute(
                """SELECT t.classifier_version,t.label,COUNT(*) AS count
                   FROM decision_traces d JOIN research_theses t ON t.id=d.thesis_id
                   GROUP BY t.classifier_version,t.label ORDER BY t.classifier_version,t.label"""
            )]
            shadows = [dict(row) for row in connection.execute(
                """SELECT id AS shadow_id,event_id,symbol,created_at,signal_type,proposed_side,confidence,
                          proposed_notional,proposed_entry,failed_gate,hypothetical,evaluation_status,outcomes_json
                   FROM shadow_signals ORDER BY id DESC"""
            )]
            calibration_samples = []
            for shadow in shadows:
                outcomes = json.loads(shadow["outcomes_json"] or "{}")
                if not outcomes:
                    continue
                horizon = max(outcomes, key=lambda value: int(value))
                outcome = outcomes[horizon]
                calibration_samples.append({"confidence": shadow["confidence"],
                                            "abnormal_return": outcome["strategy_return"],
                                            "direction_correct": outcome["strategy_return"] > 0})
            return {"totals": totals, "by_stage": by_stage,
                    "by_reason": [{"reason": key, "count": value} for key, value in
                                  sorted(by_reason.items(), key=lambda item: (-item[1], item[0]))],
                    "by_signal_type": by_type, "by_classifier": by_classifier,
                    "distributions": distributions, "shadow_signals": shadows,
                    "shadow_calibration": calibration_table(calibration_samples) if calibration_samples else [],
                    "calibration_note": "Shadow returns are raw until a same-event benchmark snapshot exists."}

    def prediction_evaluation_summary(self) -> dict:
        with self.connect() as connection:
            overall = connection.execute(
                """SELECT COUNT(*) AS evaluated_predictions,
                          AVG(direction_correct) AS directional_accuracy,
                          AVG(brier_score) AS mean_brier_score,
                          AVG(magnitude_error) AS mean_magnitude_error
                   FROM prediction_outcomes"""
            ).fetchone()
            dimensions = {
                "by_horizon": ("p.horizon_seconds", "p.horizon_seconds"),
                "by_symbol": ("p.symbol", "p.symbol"),
                "by_label": ("p.label", "p.label"),
                "by_category": ("v.category", "v.category"),
                "by_source": ("e.provider", "e.provider"),
            }
            summaries = {}
            for name, (select, group) in dimensions.items():
                summaries[name] = [dict(row) for row in connection.execute(
                    f"""SELECT {select} AS dimension,COUNT(*) AS predictions,
                               AVG(o.direction_correct) AS directional_accuracy,
                               AVG(o.brier_score) AS mean_brier_score,
                               AVG(o.magnitude_error) AS mean_magnitude_error
                        FROM prediction_outcomes o
                        JOIN predictions p ON p.id=o.prediction_id
                        JOIN events e ON e.id=p.event_id
                        JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                        GROUP BY {group} ORDER BY {group}"""
                )]
            return {"overall": dict(overall), **summaries}

    def dashboard_rows(self, limit: int = 200) -> dict[str, list[dict]]:
        with self.connect() as connection:
            events = [dict(row) for row in connection.execute(
                """SELECT e.id, e.provider, e.canonical_url, v.title, v.published_at, v.retrieved_at,
                   v.authority, v.category, v.timing, v.expected_release_at, v.update_of_external_id,
                   v.summary, e.latest_version,
                   (SELECT GROUP_CONCAT(x.symbol) FROM event_exposures x
                    WHERE x.event_id=e.id AND x.version=e.latest_version) AS mapped_securities,
                   CAST((julianday(v.retrieved_at)-julianday(COALESCE(v.published_at, v.expected_release_at)))*86400 AS INTEGER) AS detection_latency_seconds
                   FROM events e JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                   ORDER BY v.retrieved_at DESC LIMIT ?""", (limit,)
            )]
            exposures = [dict(row) for row in connection.execute(
                "SELECT event_id, category, symbol, rationale FROM event_exposures ORDER BY event_id DESC"
            )]
            reactions = [dict(row) for row in connection.execute(
                """SELECT r.event_id, r.symbol, r.horizon_seconds, r.observed_at, r.price, r.provider,
                   CASE WHEN b.price IS NOT NULL AND b.price != 0 THEN r.price / b.price - 1 ELSE NULL END AS return_from_detection
                   FROM market_reactions r
                   LEFT JOIN market_reactions b ON b.event_id=r.event_id AND b.symbol=r.symbol AND b.horizon_seconds=-1
                   ORDER BY r.observed_at DESC LIMIT ?""", (limit,)
            )]
            health = [dict(row) for row in connection.execute(
                """SELECT r.provider, r.status, r.completed_at, r.records_seen, r.records_created, r.error,
                   p.adapter_type, p.polling_seconds, p.last_success_at, p.next_poll_at, p.cursor
                   FROM ingestion_runs r LEFT JOIN provider_state p ON p.provider=r.provider
                   WHERE p.provider IS NOT NULL AND p.active=1
                   AND r.id IN (SELECT MAX(id) FROM ingestion_runs WHERE status!='running'
                   GROUP BY provider) ORDER BY r.provider"""
            )]
            upcoming = [dict(row) for row in connection.execute(
                """SELECT provider, title, category, expected_release_at, canonical_url, status
                   FROM scheduled_releases WHERE expected_release_at>=? AND status='upcoming'
                   ORDER BY expected_release_at LIMIT ?""",
                (isoformat(utc_now()), limit),
            )]
            predictions = [dict(row) for row in connection.execute(
                "SELECT event_id, symbol, created_at, label, horizon_seconds, confidence, rationale FROM predictions ORDER BY id DESC LIMIT ?", (limit,)
            )]
            prediction_outcomes = [dict(row) for row in connection.execute(
                """SELECT p.event_id,p.symbol,p.label,p.confidence,p.horizon_seconds,
                          o.actual_return,o.direction_correct,o.brier_score,o.magnitude_error,o.evaluated_at
                   FROM prediction_outcomes o JOIN predictions p ON p.id=o.prediction_id
                   ORDER BY o.evaluated_at DESC LIMIT ?""", (limit,)
            )]
            ranked = [dict(row) for row in connection.execute(
                """SELECT c.id AS cluster_id, c.representative_title AS event, c.category,
                   ROUND(MAX(i.score), 1) AS impact_score, i.band AS impact_band,
                   i.direction, i.expected_abs_move_low, i.expected_abs_move_high,
                   i.horizon_seconds, ROUND(i.confidence, 2) AS confidence,
                   COUNT(m.event_id) AS aggregated_reports, c.first_seen_at, c.last_seen_at,
                   GROUP_CONCAT(DISTINCT e.provider) AS sources
                   FROM event_clusters c
                   JOIN event_cluster_members m ON m.cluster_id=c.id
                   JOIN events e ON e.id=m.event_id
                   JOIN impact_estimates i ON i.event_id=m.event_id
                   GROUP BY c.id
                   ORDER BY MAX(i.score) DESC, c.last_seen_at DESC LIMIT ?""", (limit,)
            )]
            theses = [dict(row) for row in connection.execute(
                """SELECT t.id AS thesis_id, t.event_id, t.label, t.symbol, t.category, t.confidence, t.horizon_seconds, t.expires_at,
                   CASE WHEN t.label='NO_ACTION' THEN 'rejected'
                        WHEN t.expires_at<=? THEN 'expired'
                        WHEN a.status='move_exhausted' THEN 'exhausted'
                        WHEN a.status='active_reaction' THEN 'active'
                        ELSE 'monitoring' END AS effective_status,
                   a.status AS reaction_status, t.signal_type,t.direction,t.relationship_type,
                   t.expected_move_low,t.expected_move_high,t.remaining_move_score,
                   t.causal_mechanism, t.evidence_json, t.counterarguments_json,
                   t.gate_reasons_json, t.classifier_version, t.prompt_version
                   FROM research_theses t LEFT JOIN reaction_assessments a
                   ON a.event_id=t.event_id AND a.symbol=t.symbol ORDER BY t.id DESC LIMIT ?""",
                (isoformat(utc_now()), limit),
            )]
            classification_runs = [dict(row) for row in connection.execute(
                """SELECT event_id, event_version, classifier_version, completed_at, latency_ms, status,
                   input_tokens, output_tokens, total_tokens FROM classification_runs ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            reaction_assessments = [dict(row) for row in connection.execute(
                """SELECT event_id, symbol, assessed_at, status, observed_return, expected_move_low,
                   expected_move_high, remaining_edge, rationale FROM reaction_assessments
                   ORDER BY assessed_at DESC LIMIT ?""", (limit,)
            )]
            feature_rows = [dict(row) for row in connection.execute(
                """SELECT event_id,symbol,calculated_at,initial_reaction_pct,market_adjusted_reaction_pct,
                          abnormal_volume,realized_volatility_change,reaction_speed,move_exhaustion_score,
                          remaining_move_score,signal_decay,expected_holding_period,state
                   FROM reaction_features ORDER BY calculated_at DESC LIMIT ?""", (limit,)
            )]
            liquidity = [dict(row) for row in connection.execute(
                """SELECT event_id, symbol, observed_at, bid, ask, midpoint, spread_bps, provider, status, error
                   FROM liquidity_snapshots ORDER BY requested_at DESC LIMIT ?""", (limit,)
            )]
            intents = [dict(row) for row in connection.execute(
                """SELECT i.id AS intent_id, i.thesis_id, i.symbol, i.side, i.notional, i.created_at,
                   i.expires_at, i.status, i.approved_at, i.approved_by, i.last_error,
                   b.broker_order_id, b.status AS broker_status, b.filled_qty, b.filled_avg_price
                   FROM order_intents i LEFT JOIN broker_orders b ON b.intent_id=i.id
                   ORDER BY i.id DESC LIMIT ?""", (limit,)
            )]
            risk_checks = [dict(row) for row in connection.execute(
                """SELECT intent_id, checked_at, allowed, reasons_json, context_json
                   FROM risk_checks ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            reconciliations = [dict(row) for row in connection.execute(
                """SELECT completed_at, status, mismatch_count, details_json
                   FROM reconciliation_runs ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            control = [dict(row) for row in connection.execute(
                "SELECT frozen, reason, updated_at FROM execution_control WHERE id=1"
            )]
            automation_runs = [dict(row) for row in connection.execute(
                """SELECT completed_at, status, entries_submitted, exits_submitted, decisions_rejected, details_json
                   FROM automation_runs ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            automation_decisions = [dict(row) for row in connection.execute(
                """SELECT thesis_id, decided_at, decision, reasons_json, intent_id
                   FROM automation_decisions ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            managed_positions = [dict(row) for row in connection.execute(
                """SELECT id AS position_id, symbol, side, quantity, entry_price, opened_at, exit_due_at,
                   status, closed_at, entry_intent_id, exit_intent_id FROM managed_paper_positions
                   ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            provider_metrics = [dict(row) for row in connection.execute(
                """SELECT p.provider, p.adapter_type, p.polling_seconds,
                   ROUND(100.0 * SUM(CASE WHEN r.status='ok' THEN 1 ELSE 0 END) / COUNT(r.id), 1) AS success_rate_pct,
                   COUNT(r.id) AS ingestion_runs, SUM(r.records_created) AS events_created,
                   (SELECT COUNT(*) FROM events e WHERE e.provider=p.provider) AS stored_events,
                   (SELECT ROUND(AVG((julianday(v.retrieved_at)-julianday(v.published_at))*86400),1)
                    FROM events e JOIN event_versions v ON v.event_id=e.id AND v.version=e.latest_version
                    WHERE e.provider=p.provider AND v.published_at IS NOT NULL) AS avg_detection_latency_seconds,
                   (SELECT COUNT(*) FROM event_versions v JOIN events e ON e.id=v.event_id
                    WHERE e.provider=p.provider AND v.version>1) AS correction_versions
                   FROM provider_state p LEFT JOIN ingestion_runs r ON r.provider=p.provider
                   GROUP BY p.provider ORDER BY p.provider"""
            )]
            replay_runs = [dict(row) for row in connection.execute(
                """SELECT id AS run_id, created_at, as_of, manifest_hash, dataset_hash, status,
                   supported_events, unsupported_events FROM replay_runs ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            replay_results = [dict(row) for row in connection.execute(
                """SELECT run_id, event_id, symbol, label, entry_horizon_seconds, exit_horizon_seconds,
                   gross_return, net_return, status, reason FROM replay_results ORDER BY run_id DESC LIMIT ?""", (limit,)
            )]
            long_term = [dict(row) for row in connection.execute(
                """SELECT as_of, symbol, score, target_weight, feature_version, evidence_json, status,
                   created_at, updated_at, invalidation_reason
                   FROM long_term_recommendations ORDER BY as_of DESC, score DESC LIMIT ?""", (limit,)
            )]
            strategy_targets = [dict(row) for row in connection.execute(
                """SELECT t.book_name,t.symbol,t.target_weight,t.score,t.as_of,t.status,
                   CASE WHEN p.symbol IS NOT NULL AND p.status IN ('open','exit_pending') THEN 1 ELSE 0 END AS rapid_conflict
                   FROM strategy_targets t LEFT JOIN managed_paper_positions p ON p.symbol=t.symbol
                   ORDER BY t.book_name,t.target_weight DESC"""
            )]
            backtests = [dict(row) for row in connection.execute(
                """SELECT id AS run_id, created_at, engine_version, manifest_hash, ending_equity, benchmark_return
                   FROM backtest_runs ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            alerts = [dict(row) for row in connection.execute(
                """SELECT created_at,severity,component,message,resolved_at FROM operational_alerts
                   ORDER BY id DESC LIMIT ?""", (limit,)
            )]
            assets = [dict(row) for row in connection.execute(
                """SELECT symbol,name,asset_type,exchange,sector,industry,cik,updated_at
                   FROM assets ORDER BY symbol LIMIT ?""", (limit,)
            )]
            universe_members = [dict(row) for row in connection.execute(
                """SELECT symbol,effective_from,effective_to,asset_type,sector,source_url,source_name
                   FROM universe_members ORDER BY effective_from DESC,symbol LIMIT ?""", (limit,)
            )]
            relationships = [dict(row) for row in connection.execute(
                """SELECT source_symbol,target,relationship_type,direction,confidence,evidence_url,
                   valid_from,valid_to,last_verified_at FROM asset_relationships
                   ORDER BY confidence DESC,source_symbol LIMIT ?""", (limit,)
            )]
            stock_impacts = [dict(row) for row in connection.execute(
                """SELECT event_id,event_version,symbol,mechanism,direction,effect_type,confidence,
                   horizon_seconds,causal_chain,evidence_json,discovery_path,intelligence_version,created_at
                   FROM event_stock_impacts ORDER BY event_id DESC,confidence DESC LIMIT ?""", (limit,)
            )]
            return {"events": events, "ranked": ranked, "exposures": exposures, "reactions": reactions,
                    "health": health, "predictions": predictions, "prediction_outcomes": prediction_outcomes,
                    "prediction_evaluation": self.prediction_evaluation_summary(), "theses": theses,
                    "decision_diagnostics": self.decision_diagnostics(),
                    "classification_runs": classification_runs, "reaction_assessments": reaction_assessments,
                    "reaction_features": feature_rows,
                    "liquidity": liquidity, "upcoming": upcoming, "intents": intents,
                    "risk_checks": risk_checks, "reconciliations": reconciliations, "execution_control": control,
                    "automation_runs": automation_runs, "automation_decisions": automation_decisions,
                    "managed_positions": managed_positions, "provider_metrics": provider_metrics,
                    "replay_runs": replay_runs, "replay_results": replay_results,
                    "long_term_recommendations": long_term, "backtests": backtests,
                    "operational_alerts": alerts, "strategy_targets": strategy_targets,
                    "assets": assets, "asset_relationships": relationships,
                    "universe_members": universe_members,
                    "stock_impacts": stock_impacts}

    def store_long_term_facts(self, facts, source: str, ingested_at: datetime) -> int:
        written = 0
        with self.connect() as connection:
            for fact in facts:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO long_term_facts(symbol,metric,value,period_end,available_at,
                       accession,source,ingested_at) VALUES (?,?,?,?,?,?,?,?)""",
                    (fact.symbol, fact.metric, fact.value, isoformat(fact.period_end), isoformat(fact.available_at),
                     fact.accession, source, isoformat(ingested_at)),
                )
                written += cursor.rowcount
        return written

    def store_universe_members(self, members) -> int:
        written = 0
        with self.connect() as connection:
            for member in members:
                cursor = connection.execute(
                    """INSERT OR REPLACE INTO universe_members(symbol,effective_from,effective_to,asset_type,
                       sector,source_url,source_name) VALUES (?,?,?,?,?,?,?)""",
                    (member.symbol.upper(), isoformat(member.effective_from),
                     isoformat(member.effective_to) if member.effective_to else None, member.asset_type,
                     member.sector, member.source_url, member.source_name),
                )
                written += cursor.rowcount
        return written

    def universe_as_of(self, as_of: datetime):
        from .universe import ResearchUniverse, UniverseMember
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT symbol,effective_from,effective_to,asset_type,sector,source_url,source_name
                   FROM universe_members WHERE effective_from<=? AND (effective_to IS NULL OR effective_to>=?)""",
                (isoformat(as_of), isoformat(as_of)),
            ).fetchall()
        return ResearchUniverse([UniverseMember(
            row["symbol"], parse_timestamp(row["effective_from"]), parse_timestamp(row["effective_to"]),
            row["asset_type"], row["sector"], row["source_url"], row["source_name"],
        ) for row in rows])

    def store_universe_members(self, members) -> int:
        written = 0
        with self.connect() as connection:
            for member in members:
                cursor = connection.execute(
                    """INSERT OR REPLACE INTO universe_members(symbol,effective_from,effective_to,asset_type,
                       sector,source_url,source_name) VALUES (?,?,?,?,?,?,?)""",
                    (member.symbol.upper(), isoformat(member.effective_from),
                     isoformat(member.effective_to) if member.effective_to else None, member.asset_type,
                     member.sector, member.source_url, member.source_name),
                )
                written += cursor.rowcount
        return written

    def universe_as_of(self, as_of: datetime):
        from .universe import ResearchUniverse, UniverseMember
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT symbol,effective_from,effective_to,asset_type,sector,source_url,source_name
                   FROM universe_members WHERE effective_from<=? AND (effective_to IS NULL OR effective_to>=?)""",
                (isoformat(as_of), isoformat(as_of)),
            ).fetchall()
        return ResearchUniverse([UniverseMember(
            row["symbol"], parse_timestamp(row["effective_from"]), parse_timestamp(row["effective_to"]),
            row["asset_type"], row["sector"], row["source_url"], row["source_name"],
        ) for row in rows])

    def long_term_facts_as_of(self, as_of: datetime):
        from .long_term import PointInTimeFact
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT symbol,metric,value,period_end,available_at,accession FROM long_term_facts
                   WHERE available_at<=? ORDER BY symbol,metric,available_at""", (isoformat(as_of),)
            ).fetchall()
        return [PointInTimeFact(row["symbol"], row["metric"], row["value"], parse_timestamp(row["period_end"]),
                                parse_timestamp(row["available_at"]), row["accession"]) for row in rows]

    def stock_intelligence_signals_as_of(self, as_of: datetime) -> list[dict]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(
                """SELECT symbol,direction,effect_type,confidence,horizon_seconds,mechanism,causal_chain
                   FROM event_stock_impacts WHERE created_at<=? AND horizon_seconds>=86400
                   ORDER BY created_at DESC""", (isoformat(as_of),)
            )]

    def store_long_term_recommendations(self, as_of: datetime, portfolio: list[dict], version: str) -> int:
        with self.connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO strategy_books(name,mode,created_at) VALUES ('long_term','research_only',?)",
                (isoformat(as_of),),
            )
            selected = {row["symbol"] for row in portfolio}
            if selected:
                placeholders = ",".join("?" for _ in selected)
                connection.execute(
                    f"""UPDATE long_term_recommendations SET status='superseded', updated_at=?,
                       invalidation_reason='not selected by latest research run'
                       WHERE status='active' AND symbol NOT IN ({placeholders})""",
                    (isoformat(as_of), *sorted(selected)),
                )
            else:
                connection.execute(
                    """UPDATE long_term_recommendations SET status='superseded', updated_at=?,
                       invalidation_reason='no securities selected by latest research run' WHERE status='active'""",
                    (isoformat(as_of),),
                )
            for row in portfolio:
                connection.execute(
                    """INSERT OR REPLACE INTO long_term_recommendations(as_of,symbol,score,target_weight,
                       feature_version,evidence_json,status,created_at,updated_at) VALUES (?,?,?,?,?,?,'active',?,?)""",
                    (isoformat(as_of), row["symbol"], row["score"], row["target_weight"], version,
                     json.dumps(row, sort_keys=True), isoformat(as_of), isoformat(as_of)),
                )
                connection.execute(
                    """INSERT INTO strategy_targets(book_name,symbol,target_weight,score,as_of,status)
                       VALUES ('long_term',?,?,?,?,'research_only') ON CONFLICT(book_name,symbol) DO UPDATE SET
                       target_weight=excluded.target_weight,score=excluded.score,as_of=excluded.as_of,status=excluded.status""",
                    (row["symbol"], row["target_weight"], row["score"], isoformat(as_of)),
                )
            for symbol in set(row[0] for row in connection.execute(
                "SELECT symbol FROM strategy_targets WHERE book_name='long_term'"
            )) - selected:
                connection.execute("DELETE FROM strategy_targets WHERE book_name='long_term' AND symbol=?", (symbol,))
        return len(portfolio)

    def invalidate_long_term_thesis(self, symbol: str, reason: str, when: datetime) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """UPDATE long_term_recommendations SET status='invalidated', invalidation_reason=?, updated_at=?
                   WHERE symbol=? AND status='active'""", (reason, isoformat(when), symbol.upper()),
            )
            connection.execute(
                "UPDATE strategy_targets SET status='invalidated' WHERE book_name='long_term' AND symbol=?",
                (symbol.upper(),),
            )
            return cursor.rowcount

    def store_backtest(self, config: dict, result: dict) -> int:
        with self.connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO backtest_runs(created_at,engine_version,manifest_hash,config_json,
                   result_json,ending_equity,benchmark_return) VALUES (?,?,?,?,?,?,?)""",
                (isoformat(utc_now()), result["version"], result["manifest"], json.dumps(config, sort_keys=True),
                 json.dumps(result, sort_keys=True), result["ending_equity"], result["benchmark_return"]),
            )
            return int(connection.execute(
                "SELECT id FROM backtest_runs WHERE manifest_hash=?", (result["manifest"],)
            ).fetchone()[0])

    def record_operational_alert(self, severity: str, component: str, message: str, when: datetime) -> None:
        fingerprint = hashlib.sha256(f"{severity}:{component}:{message}".encode()).hexdigest()
        with self.connect() as connection:
            connection.execute(
                """INSERT INTO operational_alerts(fingerprint,created_at,severity,component,message)
                   VALUES (?,?,?,?,?) ON CONFLICT(fingerprint) DO UPDATE SET resolved_at=NULL""",
                (fingerprint, isoformat(when), severity, component, message),
            )
