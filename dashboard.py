from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import csv
import io
import sqlite3
from dataclasses import asdict
import sys

import streamlit as st


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from finance_ai.config import Settings
from finance_ai.execution import PaperExecutionService, PaperRiskLimits
from finance_ai.automation import AutomaticPaperPilot, AutomationPolicy
from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.providers.alpaca_paper import AlpacaPaperBroker
from finance_ai.providers.sec_fundamentals import SecCompanyFactsAdapter
from finance_ai.storage import Database
from finance_ai.replay import HistoricalEventReplay, ReplayConfig
from finance_ai.long_term import LongTermMonitor, LongTermResearch, PointInTimeFact
from finance_ai.universe import UniverseMember
from finance_ai.backtest import (AsOfContext, BacktestConfig, MomentumBacktester, PointInTimeBar,
                                 PointInTimeUniverse)
from finance_ai.operations import backup_database, operational_health, supervise
from finance_ai.timeutils import parse_timestamp, utc_now


st.set_page_config(page_title="Finance AI — Paper trading", page_icon=":material/monitoring:", layout="wide")
section = st.sidebar.radio("Research workspace", ["Control center", "Paper trial", "Rapid events", "Move forecasts", "Corporate filings", "Public official trades", "Source timing"])
if section == 'Move forecasts':
    from finance_ai.impact_ui import render
    render(ROOT)
    st.stop()
if section == 'Control center':
    from finance_ai.control_ui import render
    render(Settings.from_env(ROOT).database_path, ROOT)
    st.stop()
if section == 'Source timing':
    from finance_ai.source_quality import audit
    st.title('Source timing')
    st.caption('First captures in the last 48 hours. Backfill, polling cadence and PC downtime affect these measurements. Source timestamps are reported rather than independently certified.')
    try:
        quality = audit(Settings.from_env(ROOT).database_path)
        st.metric('First-captured events', quality['first_capture_events'])
        st.caption('Freshness window: 15 minutes. Missing and future timestamps remain in the denominator. These are information-access measurements, not trading returns or prediction accuracy.')
        if quality['providers']:
            st.dataframe([{'Provider': provider, **values} for provider, values in quality['providers'].items()], hide_index=True, width='stretch')
        else:
            st.info('No first captures were recorded in this window.')
    except (OSError, ValueError, sqlite3.Error) as exc:
        st.warning(f'Source timing is unavailable: {type(exc).__name__}')
    from finance_ai.event_rejection_counts import audit as gate_audit
    st.subheader("Why events did not produce signals")
    st.caption("Last seven days · Latest rule-based version per event. Reasons can overlap. Quotes only means no other rejection was recorded. Direction still requires separate evidence.")
    try:
        gate_rows = gate_audit(Settings.from_env(ROOT).database_path)
        if gate_rows:
            cols = st.columns(3)
            for col, key in zip(cols, ("Events", "Directional", "Quotes only")):
                col.metric(key, f"{sum(row[key] for row in gate_rows):,}")
            st.dataframe(gate_rows, hide_index=True, width="stretch")
        else:
            st.info("No rule-based classifications in this window.")
    except (OSError, ValueError, sqlite3.Error, TypeError):
        st.warning("Could not verify the event decision history.")
    st.stop()
if section == 'Paper trial':
    from finance_ai.trial_ui import render
    render(Settings.from_env(ROOT).database_path,ROOT)
    st.stop()
if section == "Public official trades":
    from finance_ai.official_trades_ui import render
    render(Settings.from_env(ROOT).database_path, ROOT)
    st.stop()
if section == 'Corporate filings':
    from finance_ai.filing_research_ui import render
    render(Settings.from_env(ROOT).database_path)
    st.stop()

st.title("Rapid Event Observer")
st.caption("Official and broad-news research with bounded automatic Alpaca paper execution. Live trading is unavailable.")

settings = Settings.from_env(ROOT)
database = Database(settings.database_path)
database.initialize()


@st.cache_data(ttl=5)
def load_dashboard_rows(database_path: str):
    return Database(Path(database_path)).dashboard_rows()


def paper_executor() -> PaperExecutionService:
    if not settings.alpaca_api_key or not settings.alpaca_secret_key:
        raise ValueError("Alpaca credentials are not configured")
    return PaperExecutionService(
        database,
        AlpacaPaperBroker(settings.alpaca_api_key, settings.alpaca_secret_key),
        AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, settings.alpaca_data_feed),
        PaperRiskLimits(settings.paper_max_order_notional, settings.paper_max_position_notional,
                        settings.paper_max_daily_loss),
        armed=settings.paper_trading_armed,
    )


if st.button("Refresh", type="primary"):
    load_dashboard_rows.clear()
    st.rerun()

rows = load_dashboard_rows(str(settings.database_path))
events = rows["events"]
ranked = rows["ranked"]
health = rows["health"]
reactions = rows["reactions"]
theses = rows["theses"]
classification_runs = rows.get("classification_runs", [])
reaction_assessments = rows.get("reaction_assessments", [])
liquidity = rows.get("liquidity", [])
intents = rows.get("intents", [])
decision_diagnostics = rows.get("decision_diagnostics", {})

ok_runs = sum(1 for row in health if row["status"] == "ok")
errors = sum(1 for row in health if row["status"] == "error")
mapped_event_ids = {row["event_id"] for row in rows["exposures"]}
active_theses = sum(1 for row in theses if row.get("effective_status") == "active")
latencies = [row["detection_latency_seconds"] for row in events if row.get("detection_latency_seconds") is not None]
average_latency = round(sum(latencies) / len(latencies), 1) if latencies else None

with st.container(horizontal=True):
    st.metric("Stored events", len(events), border=True)
    st.metric("Aggregated events", len(ranked), border=True)
    st.metric("Mapped events", len(mapped_event_ids), border=True)
    st.metric("Reaction snapshots", len(reactions), border=True)
    st.metric("Research theses", len(theses), border=True)
    st.metric("Reaction assessments", len(reaction_assessments), border=True)
    st.metric("Liquidity checks", len(liquidity), border=True)
    st.metric("Active theses", active_theses, border=True)
    st.metric("Recent provider errors", errors, border=True)
    st.metric("Average detection latency", f"{average_latency:.1f}s" if average_latency is not None else "n/a", border=True)

with st.container(border=True):
    st.subheader("Provider health")
    if health:
        st.dataframe(health, hide_index=True)
    else:
        st.caption("No ingestion runs recorded.")

with st.container(border=True):
    st.subheader("Provider coverage and latency")
    st.dataframe(rows.get("provider_metrics", []), hide_index=True)

with st.container(border=True):
    st.subheader("Scheduled upcoming releases")
    if rows.get("upcoming"):
        st.dataframe(
            rows["upcoming"], hide_index=True,
            column_config={"canonical_url": st.column_config.LinkColumn("Official schedule")},
        )
    else:
        st.info("No upcoming scheduled releases are stored yet.")

with st.container(border=True):
    st.subheader("Predicted market impact — high to low")
    st.caption(
        "Phase-1 heuristic estimates are transparent priors, not trade signals. Expected move is an absolute range; "
        "direction remains uncertain until surprise and security-specific exposure are analyzed."
    )
    if ranked:
        st.dataframe(
            ranked,
            hide_index=True,
            column_config={
                "impact_score": st.column_config.ProgressColumn("Impact score", min_value=0, max_value=100, format="%.1f"),
                "expected_abs_move_low": st.column_config.NumberColumn("Expected move low", format="percent"),
                "expected_abs_move_high": st.column_config.NumberColumn("Expected move high", format="percent"),
                "confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1, format="%.2f"),
            },
        )
    else:
        st.info("No ranked event clusters are available yet.")

with st.container(border=True):
    st.subheader("Latest events by source")
    if events:
        st.dataframe(
            events,
            hide_index=True,
            column_config={"canonical_url": st.column_config.LinkColumn("Source")},
        )
    else:
        st.info("No events stored yet. Run `python -m finance_ai.cli run-once` after configuring the environment.")

left, right = st.columns(2)
with left:
    with st.container(border=True):
        st.subheader("Deterministic exposure mappings")
        if rows["exposures"]:
            st.dataframe(rows["exposures"], hide_index=True)
        else:
            st.caption("No configured keyword rules matched the stored events.")
with right:
    with st.container(border=True):
        st.subheader("Market reactions")
        if reactions:
            st.dataframe(
                reactions,
                hide_index=True,
                column_config={"return_from_detection": st.column_config.NumberColumn("Return from detection", format="percent")},
            )
        else:
            st.caption("No due reaction snapshots have been captured, or Alpaca market-data credentials are not configured.")

with st.container(border=True):
    st.subheader("Company and asset intelligence")
    st.caption(
        "Persistent, sourced relationships discover affected securities even when an article does not name them. "
        "Confidence and effect type distinguish direct, second-order, macro, and uncertain paths."
    )
    intelligence_tabs = st.tabs(["Event-to-stock impacts", "Covered assets", "Relationship graph"])
    with intelligence_tabs[0]:
        if rows.get("stock_impacts"):
            st.dataframe(
                rows["stock_impacts"], hide_index=True,
                column_config={
                    "confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1, format="%.2f"),
                    "evidence_json": st.column_config.JsonColumn("Evidence"),
                },
            )
        else:
            st.info("No stock-specific impact paths have been generated yet.")
    with intelligence_tabs[1]:
        st.dataframe(rows.get("assets", []), hide_index=True)
    with intelligence_tabs[2]:
        st.dataframe(
            rows.get("asset_relationships", []), hide_index=True,
            column_config={"evidence_url": st.column_config.LinkColumn("Evidence")},
        )

with st.container(border=True):
    st.subheader("Liquidity and spread checks")
    if liquidity:
        st.dataframe(
            liquidity,
            hide_index=True,
            column_config={
                "bid": st.column_config.NumberColumn("Bid", format="$%.4f"),
                "ask": st.column_config.NumberColumn("Ask", format="$%.4f"),
                "midpoint": st.column_config.NumberColumn("Midpoint", format="$%.4f"),
                "spread_bps": st.column_config.NumberColumn("Spread", format="%.1f bps"),
            },
        )
    else:
        st.info("No liquidity snapshots have been captured yet.")

with st.container(border=True):
    st.subheader("Remaining-edge monitor")
    if reaction_assessments:
        st.dataframe(
            reaction_assessments,
            hide_index=True,
            column_config={
                "observed_return": st.column_config.NumberColumn("Observed return", format="percent"),
                "expected_move_low": st.column_config.NumberColumn("Expected low", format="percent"),
                "expected_move_high": st.column_config.NumberColumn("Expected high", format="percent"),
                "remaining_edge": st.column_config.NumberColumn("Remaining magnitude", format="percent"),
            },
        )
    else:
        st.info("No market-reaction baselines have been assessed yet.")
    if rows.get("reaction_features"):
        st.dataframe(
            rows["reaction_features"], hide_index=True,
            column_config={
                "initial_reaction_pct": st.column_config.NumberColumn("Initial reaction", format="percent"),
                "market_adjusted_reaction_pct": st.column_config.NumberColumn("Market-adjusted reaction", format="percent"),
                "move_exhaustion_score": st.column_config.ProgressColumn("Exhaustion", min_value=0, max_value=1),
                "remaining_move_score": st.column_config.ProgressColumn("Remaining move", min_value=0, max_value=1),
                "signal_decay": st.column_config.ProgressColumn("Signal decay", min_value=0, max_value=1),
            },
        )

with st.container(border=True):
    st.subheader("Phase 10 decision diagnostics")
    totals = decision_diagnostics.get("totals", {})
    with st.container(horizontal=True):
        st.metric("Evaluated theses", totals.get("total_theses") or 0, border=True)
        st.metric("Candidates before or after gates",
                  totals.get("actionable_before_or_after_gates") or 0, border=True)
        st.metric("Rejected", totals.get("rejected") or 0, border=True)
        st.metric("Shadow signals", len(decision_diagnostics.get("shadow_signals", [])), border=True)
        mapping_confidence = totals.get("mean_mapping_confidence")
        st.metric("Mean mapping confidence",
                  f"{mapping_confidence:.1%}" if mapping_confidence is not None else "n/a", border=True)
    if st.button("Rebuild decision audit", icon=":material/fact_check:"):
        result = database.refresh_decision_analytics(utc_now(), settings.auto_order_notional, full_rebuild=True)
        result["evaluated_shadow_outcomes"] = database.refresh_shadow_outcomes(utc_now())
        load_dashboard_rows.clear()
        st.success(f"Reconstructed {result['traces']} theses; added {result['new_shadows']} shadow signals")
        st.rerun()
    diagnostic_tabs = st.tabs(["Rejection funnel", "Reasons", "Distributions", "Shadow signals"])
    with diagnostic_tabs[0]:
        st.dataframe(decision_diagnostics.get("by_stage", []), hide_index=True)
        st.dataframe(decision_diagnostics.get("by_signal_type", []), hide_index=True)
        st.dataframe(decision_diagnostics.get("by_classifier", []), hide_index=True)
    with diagnostic_tabs[1]:
        st.dataframe(decision_diagnostics.get("by_reason", []), hide_index=True)
    with diagnostic_tabs[2]:
        distribution = st.segmented_control(
            "Distribution", ["confidence", "impact", "freshness", "expected_move"],
            default="impact", key="phase10_distribution",
        )
        data = decision_diagnostics.get("distributions", {}).get(distribution, [])
        if data:
            st.bar_chart(data, x="bucket", y="count")
        else:
            st.caption("No reconstructed decision data is available for this distribution.")
    with diagnostic_tabs[3]:
        st.caption("Hypothetical observations only. These rows cannot create order intents or broker orders.")
        st.dataframe(
            decision_diagnostics.get("shadow_signals", []), hide_index=True,
            column_config={
                "confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1, format="%.2f"),
                "outcomes_json": st.column_config.JsonColumn("Point-in-time outcomes"),
            },
        )
        if decision_diagnostics.get("shadow_calibration"):
            st.markdown("**Shadow confidence calibration**")
            st.caption(decision_diagnostics.get("calibration_note", ""))
            st.dataframe(decision_diagnostics["shadow_calibration"], hide_index=True)

with st.container(border=True):
    st.subheader("Phase 2 candidate theses")
    if theses:
        st.dataframe(
            theses,
            hide_index=True,
            column_config={
                "confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1, format="%.2f"),
                "evidence_json": st.column_config.JsonColumn("Evidence"),
                "counterarguments_json": st.column_config.JsonColumn("Counterarguments"),
                "gate_reasons_json": st.column_config.JsonColumn("Gate reasons"),
            },
        )
    else:
        st.info("No Phase 2 theses have been classified yet.")

with st.container(border=True):
    st.subheader("Paper execution controls")
    frozen = bool(rows.get("execution_control") and rows["execution_control"][0]["frozen"])
    mode = "FROZEN" if frozen else ("ARMED" if settings.paper_trading_armed else "DISABLED")
    st.metric("Execution mode", mode)
    if st.button("Activate kill switch", icon=":material/emergency_home:", disabled=frozen):
        database.set_execution_frozen(True, "manually activated from dashboard")
        load_dashboard_rows.clear()
        st.rerun()
    if frozen:
        with st.form("unfreeze_execution"):
            acknowledge = st.checkbox("I reviewed and resolved the reconciliation problem")
            if st.form_submit_button("Clear execution freeze", disabled=not acknowledge):
                database.set_execution_frozen(False, "manually cleared after review")
                load_dashboard_rows.clear()
                st.rerun()

    candidates = [row for row in theses if row["label"] in {"LONG_CANDIDATE", "SHORT_CANDIDATE"}
                  and row["effective_status"] in {"active", "monitoring"}]
    credentials_ready = bool(settings.alpaca_api_key and settings.alpaca_secret_key)
    st.caption(
        "The controls below are only for placing a manual test order. "
        "Automatic paper trading does not use this approval form."
    )
    with st.form("paper_order_approval"):
        options = {f"#{row['thesis_id']} {row['label']} {row['symbol']}": row for row in candidates}
        selected = st.selectbox("Candidate thesis", list(options), disabled=not options)
        notional = st.number_input(
            "Order notional", min_value=1.0, max_value=settings.paper_max_order_notional,
            value=min(25.0, settings.paper_max_order_notional), step=1.0,
        )
        confirmed = st.checkbox("I approve this one Alpaca paper order")
        submitted = st.form_submit_button(
            "Approve paper order", icon=":material/check_circle:",
            disabled=not (options and credentials_ready and settings.paper_trading_armed and not frozen and confirmed),
        )
        if submitted:
            try:
                executor = paper_executor()
                intent_id = executor.draft_from_thesis(options[selected]["thesis_id"], notional)
                result = executor.approve_and_submit(intent_id, "streamlit-manual-approval")
                load_dashboard_rows.clear()
                st.success(f"Paper intent {intent_id}: {result['status']}")
            except Exception as exc:
                st.error(f"Paper order was not submitted: {exc}")

    if intents:
        st.dataframe(intents, hide_index=True)
        cancelable = {f"#{row['intent_id']} {row['side']} {row['symbol']}": row for row in intents
                      if row["status"] in {"submitted", "partially_filled"}}
        with st.form("cancel_paper_order"):
            cancel_choice = st.selectbox("Open paper intent", list(cancelable), disabled=not cancelable)
            cancel_confirmed = st.checkbox("I approve canceling this paper order")
            if st.form_submit_button("Cancel paper order", icon=":material/cancel:",
                                     disabled=not (cancelable and credentials_ready and cancel_confirmed)):
                try:
                    paper_executor().cancel(cancelable[cancel_choice]["intent_id"])
                    load_dashboard_rows.clear()
                    st.success("Paper order cancellation requested.")
                except Exception as exc:
                    st.error(f"Paper order was not canceled: {exc}")
    else:
        st.caption("No paper order intents recorded.")

with st.container(border=True):
    st.subheader("Paper risk and reconciliation")
    if st.button("Reconcile paper account", icon=":material/sync:", disabled=not credentials_ready):
        try:
            result = paper_executor().reconcile()
            load_dashboard_rows.clear()
            st.success(f"Reconciliation: {result['status']}")
        except Exception as exc:
            st.error(f"Reconciliation failed: {exc}")
    left, right = st.columns(2)
    with left:
        st.dataframe(rows.get("risk_checks", []), hide_index=True)
    with right:
        st.dataframe(rows.get("reconciliations", []), hide_index=True)

with st.container(border=True):
    st.subheader("Automatic paper trading")
    automatic_ready = (
        settings.auto_paper_enabled
        and settings.paper_trading_armed
        and credentials_ready
        and not frozen
    )
    auto_mode = "HANDS-FREE" if automatic_ready else "NOT READY"
    status_cols = st.columns(2)
    status_cols[0].metric("Automatic paper mode", auto_mode)
    status_cols[1].metric("Per-order approval", "NOT REQUIRED" if automatic_ready else "INACTIVE")
    if automatic_ready:
        st.success(
            "Hands-free paper trading is enabled. Qualifying signals are submitted automatically "
            "after the strategy, freshness, conflict, exposure, and risk checks pass."
        )
    else:
        missing = []
        if not settings.auto_paper_enabled:
            missing.append("automatic mode")
        if not settings.paper_trading_armed:
            missing.append("paper execution")
        if not credentials_ready:
            missing.append("Alpaca paper credentials")
        if frozen:
            missing.append("execution kill switch")
        st.warning(f"Hands-free paper trading is not ready: {', '.join(missing)}.")
    policy_cols = st.columns(4)
    policy_cols[0].metric("Order notional", f"${settings.auto_order_notional:,.2f}")
    policy_cols[1].metric("Daily orders", settings.auto_max_daily_orders)
    policy_cols[2].metric("Daily notional", f"${settings.auto_max_daily_notional:,.2f}")
    policy_cols[3].metric("Concurrent positions", settings.auto_max_concurrent_positions)
    if st.button("Run cycle now", icon=":material/play_arrow:", help="Runs one extra cycle immediately.",
                 disabled=not (settings.auto_paper_enabled and settings.paper_trading_armed and credentials_ready and not frozen)):
        try:
            pilot = AutomaticPaperPilot(database, paper_executor(), AutomationPolicy(
                settings.auto_paper_enabled, settings.auto_categories, settings.auto_min_confidence,
                settings.auto_order_notional, settings.auto_max_daily_orders, settings.auto_max_daily_notional,
                settings.auto_max_concurrent_positions, settings.auto_cooldown_seconds, settings.auto_max_hold_seconds,
            ))
            result = pilot.run_once()
            load_dashboard_rows.clear()
            st.success(f"Automatic paper cycle: {result['status']}")
        except Exception as exc:
            st.error(f"Automatic paper cycle failed: {exc}")
    st.dataframe(rows.get("managed_positions", []), hide_index=True)
    auto_left, auto_right = st.columns(2)
    with auto_left:
        st.dataframe(rows.get("automation_runs", []), hide_index=True)
    with auto_right:
        st.dataframe(rows.get("automation_decisions", []), hide_index=True)

with st.container(border=True):
    st.subheader("Phase 5 historical event replay")
    replay_cols = st.columns(3)
    replay_latency = replay_cols[0].number_input("Replay latency (seconds)", min_value=1, value=30)
    replay_horizon = replay_cols[1].selectbox("Exit horizon", [300, 1800, 3600], index=2)
    replay_slippage = replay_cols[2].number_input("Round-trip slippage (bps)", min_value=0.0, value=10.0)
    if st.button("Run supported-history replay", icon=":material/history:"):
        result = HistoricalEventReplay(database).run(ReplayConfig(
            utc_now(), int(replay_latency), int(replay_horizon), float(replay_slippage)
        ))
        load_dashboard_rows.clear()
        st.success(f"Replay {result['run_id']}: {result['supported']} supported, {result['unsupported']} unsupported")
    st.dataframe(rows.get("replay_runs", []), hide_index=True)
    st.dataframe(rows.get("replay_results", []), hide_index=True)

with st.container(border=True):
    st.subheader("Phase 7 point-in-time backtest")
    bars_file = st.file_uploader("Point-in-time bars CSV", type="csv", key="pit_bars")
    if bars_file and st.button("Run point-in-time momentum backtest", icon=":material/query_stats:"):
        try:
            bars, membership = [], {}
            for row in csv.DictReader(io.StringIO(bars_file.getvalue().decode("utf-8"))):
                observed, available = parse_timestamp(row["observed_at"]), parse_timestamp(row["available_at"])
                if observed is None or available is None:
                    raise ValueError("bar timestamps must be timezone-aware")
                bars.append(PointInTimeBar(row["symbol"].upper(), observed, available, float(row["price"]),
                                           row.get("tradable", "true").lower() == "true",
                                           row.get("delisted", "false").lower() == "true"))
                if row.get("member", "true").lower() == "true":
                    membership.setdefault(observed, set()).add(row["symbol"].upper())
            config = BacktestConfig()
            result = MomentumBacktester().run(bars, PointInTimeUniverse(membership), config)
            run_id = database.store_backtest(asdict(config), result)
            load_dashboard_rows.clear()
            st.success(f"Stored point-in-time backtest {run_id}")
        except Exception as exc:
            st.error(f"Backtest rejected: {exc}")
    st.dataframe(rows.get("backtests", []), hide_index=True)

with st.container(border=True):
    st.subheader("Phase 8 point-in-time long-term research")
    universe_file = st.file_uploader("Point-in-time universe CSV", type="csv", key="pit_universe")
    if universe_file and st.button("Ingest sourced universe membership", icon=":material/playlist_add:"):
        try:
            members = []
            for row in csv.DictReader(io.StringIO(universe_file.getvalue().decode("utf-8"))):
                effective_from = parse_timestamp(row["effective_from"])
                effective_to = parse_timestamp(row.get("effective_to"))
                if effective_from is None:
                    raise ValueError("effective_from must be timezone-aware")
                members.append(UniverseMember(
                    row["symbol"].upper(), effective_from, effective_to, row["asset_type"],
                    row.get("sector", ""), row["source_url"], row["source_name"],
                ))
            stored = database.store_universe_members(members)
            load_dashboard_rows.clear()
            st.success(f"Stored {stored} dated universe memberships")
        except Exception as exc:
            st.error(f"Universe import rejected: {exc}")
    st.dataframe(
        rows.get("universe_members", []), hide_index=True,
        column_config={"source_url": st.column_config.LinkColumn("Membership evidence")},
    )
    sec_cols = st.columns(2)
    sec_symbol = sec_cols[0].text_input("SEC ticker", max_chars=10)
    sec_cik = sec_cols[1].text_input("SEC CIK", max_chars=10)
    if st.button("Fetch official SEC fundamentals", icon=":material/account_balance:",
                 disabled=not (sec_symbol and sec_cik)):
        try:
            facts = SecCompanyFactsAdapter(settings.user_agent).fetch(sec_cik, sec_symbol)
            database.store_long_term_facts(facts, "SEC Company Facts", utc_now())
            load_dashboard_rows.clear()
            st.success(f"Stored {len(facts)} point-in-time SEC features")
        except Exception as exc:
            st.error(f"SEC facts were not stored: {exc}")
    facts_file = st.file_uploader("Point-in-time facts CSV", type="csv")
    if facts_file and st.button("Ingest and rank facts", icon=":material/analytics:"):
        try:
            facts = []
            for row in csv.DictReader(io.StringIO(facts_file.getvalue().decode("utf-8"))):
                period_end, available_at = parse_timestamp(row["period_end"]), parse_timestamp(row["available_at"])
                if period_end is None or available_at is None:
                    raise ValueError("period_end and available_at must be timezone-aware")
                facts.append(PointInTimeFact(row["symbol"].upper(), row["metric"], float(row["value"]),
                                             period_end, available_at, row["accession"]))
            database.store_long_term_facts(facts, "uploaded-point-in-time-csv", utc_now())
            as_of = utc_now()
            research = LongTermResearch()
            eligible = database.universe_as_of(as_of).symbols_at(as_of) if rows.get("universe_members") else None
            rankings = research.rank(AsOfContext(as_of), database.long_term_facts_as_of(as_of),
                                     database.stock_intelligence_signals_as_of(as_of), eligible)
            portfolio = research.construct_portfolio(rankings)
            database.store_long_term_recommendations(as_of, portfolio, research.VERSION)
            load_dashboard_rows.clear()
            st.success(f"Stored {len(facts)} facts and {len(portfolio)} recommendations")
        except Exception as exc:
            st.error(f"Research import rejected: {exc}")
    st.dataframe(rows.get("long_term_recommendations", []), hide_index=True)
    if st.button("Review long-term thesis lifecycle", icon=":material/monitoring:"):
        result = LongTermMonitor(database).review(AsOfContext(utc_now()))
        load_dashboard_rows.clear()
        st.success(f"Reviewed {result['reviewed']} rankings; invalidated {result['invalidated']} theses")
    st.dataframe(rows.get("strategy_targets", []), hide_index=True)

with st.container(border=True):
    st.subheader("Phase 9 operations")
    st.json(operational_health(database))
    if st.button("Run health audit", icon=":material/health_and_safety:"):
        supervise(database)
        load_dashboard_rows.clear()
        st.rerun()
    if st.button("Create verified database backup", icon=":material/backup:"):
        result = backup_database(settings.database_path, ROOT / "backups", utc_now())
        st.success(f"Backup verified: {Path(result['path']).name}")
    st.dataframe(rows.get("operational_alerts", []), hide_index=True)

with st.container(border=True):
    st.subheader("Prediction journal")
    st.dataframe(rows["predictions"], hide_index=True)
    evaluation = rows.get("prediction_evaluation", {}).get("overall", {})
    if evaluation.get("evaluated_predictions"):
        cols = st.columns(4)
        cols[0].metric("Evaluated", evaluation["evaluated_predictions"])
        cols[1].metric("Directional accuracy", f"{evaluation['directional_accuracy']:.1%}")
        cols[2].metric("Mean Brier score", f"{evaluation['mean_brier_score']:.3f}")
        cols[3].metric("Mean magnitude error", f"{evaluation['mean_magnitude_error']:.2%}")
        st.dataframe(rows.get("prediction_outcomes", []), hide_index=True)
        breakdown = st.selectbox("Evaluation breakdown", ("by_horizon", "by_category", "by_source", "by_symbol", "by_label"))
        st.dataframe(rows["prediction_evaluation"].get(breakdown, []), hide_index=True)
    else:
        st.caption("No directional predictions have reached an exactly captured evaluation horizon yet.")

with st.container(border=True):
    st.subheader("Classifier runs")
    if classification_runs:
        st.dataframe(classification_runs, hide_index=True)
    else:
        st.caption("No classifier runs recorded yet.")

st.caption(f"Database: {settings.database_path} · Rendered {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
