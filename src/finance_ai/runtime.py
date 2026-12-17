from __future__ import annotations

import time
import json
import sys

from .operations import supervise
from .timeutils import parse_timestamp, utc_now


HISTORICAL_ENRICHMENT_BATCH = 100


def report_stage(stage: str) -> None:
    """Diagnostics contain no account payloads; stdout remains completed cycles only."""
    print(json.dumps({'runtime_stage': stage, 'observed_at': utc_now().isoformat()}), file=sys.stderr, flush=True)


def near_opening(now, opening, end_minutes):
    return opening is not None and -300 <= (now-opening).total_seconds() <= end_minutes*60


def defer_history(trial, step, now):
    plan = getattr(trial, 'plan', None)
    if not isinstance(plan, dict) or 'entry_window_end_minutes_after_open' not in plan:
        return False
    if step.get('status') == 'waiting_market_open':
        stamp = step.get('next_open')
        opening = parse_timestamp(stamp) if isinstance(stamp, str) else None
    else:
        opening = getattr(trial, '_session_open', None)
    return near_opening(now, opening, plan['entry_window_end_minutes_after_open'])


def opening_delay(poll_seconds, elapsed, now, opening, end_minutes):
    """Only shorten the idle wait. No decision or market-hours authority."""
    if not near_opening(now, opening, end_minutes):
        return poll_seconds
    return min(poll_seconds, max(15, poll_seconds-elapsed))


def wait_for_poll(delay):
    """Bound remaining idle time after resume without increasing polling frequency."""
    start = utc_now()
    remaining = delay
    while remaining > 0:
        chunk = min(5, remaining)
        time.sleep(chunk)
        remaining = min(remaining - chunk, delay - (utc_now() - start).total_seconds())


class ContinuousRuntime:
    """One restart-safe cycle for ingestion, supervision, and paper-only automation."""

    def __init__(self, observer, executor=None, pilot=None, performance_tracker=None, forecast_collector=None, paper_trial=None, distribution_refresh=None, shadow_refresh=None, news_refresh=None, inventory_refresh=None, leadership_refresh=None, dollar_refresh=None, sector_volume_refresh=None) -> None:
        self.observer = observer
        self.executor = executor
        self.pilot = pilot
        self.performance_tracker = performance_tracker
        self.forecast_collector = forecast_collector
        self.paper_trial = paper_trial
        self.distribution_refresh = distribution_refresh
        self.shadow_refresh = shadow_refresh
        self.last_shadow = None
        self.news_refresh = news_refresh
        self.inventory_refresh = inventory_refresh
        self.sector_volume_refresh = sector_volume_refresh
        self.dollar_refresh = dollar_refresh
        self.leadership_refresh = leadership_refresh

    def run_once(self) -> dict:
        report_stage('ingestion')
        result = {"observer": self.observer.run_once(force=False)}
        report_stage('decision_analytics')
        result["analytics"] = self.observer.database.refresh_decision_analytics(utc_now())
        report_stage('shadow_outcomes')
        result["analytics"]["shadow_outcomes"] = self.observer.database.refresh_shadow_outcomes(utc_now())
        report_stage('prediction_outcomes')
        result["analytics"]["prediction_outcomes"] = self.observer.database.refresh_prediction_outcomes(utc_now())
        report_stage('supervision')
        result["health"] = supervise(self.observer.database)
        report_stage('paper_reconciliation_and_automation')
        if self.pilot and self.pilot.policy.enabled and self.pilot.execution.armed:
            try:
                result["paper"] = self.pilot.run_once()
            except Exception as exc:
                self.observer.database.set_execution_frozen(True, "paper automation runtime failure")
                self.observer.database.record_operational_alert(
                    "critical", "paper_runtime", f"{type(exc).__name__}: {exc}", utc_now())
                result["paper"] = {"status": "error", "error": type(exc).__name__}
        elif self.executor:
            try:
                result["paper"] = self.executor.reconcile()
            except Exception as exc:
                self.observer.database.set_execution_frozen(True, "paper reconciliation runtime failure")
                self.observer.database.record_operational_alert(
                    "critical", "paper_reconciliation", f"{type(exc).__name__}: {exc}", utc_now())
                result["paper"] = {"status": "error", "error": type(exc).__name__}
        else:
            result["paper"] = {"status": "not_configured"}
        if self.paper_trial:
            report_stage('prospective_trial')
            try:
                result['prospective_trial']=self.paper_trial.run_once()
            except Exception as exc:
                if isinstance(exc,ValueError):
                    self.observer.database.set_execution_frozen(True,'prospective trial integrity failure')
                self.observer.database.record_operational_alert(
                    'error','prospective_trial',f'{type(exc).__name__}: {exc}',utc_now())
                result['prospective_trial']={'status':'error','error':type(exc).__name__}
        if self.performance_tracker:
            report_stage('performance_measurement')
            try:
                report = self.performance_tracker.refresh(max_age_seconds=3600)
                result["performance"] = {key: value for key, value in report.items() if key != "series"}
            except Exception as exc:
                # Measurement availability is separate from execution reconciliation.
                result["performance"] = {"status": "error", "error": type(exc).__name__}
                self.observer.database.record_operational_alert(
                    "warning", "paper_performance", f"{type(exc).__name__}: {exc}", utc_now())
        if self.forecast_collector:
            report_stage('forecast_outcomes')
            try:
                result['forecast_evaluation'] = self.forecast_collector.collect()
            except Exception as exc:
                result['forecast_evaluation'] = {'status': 'error', 'error': type(exc).__name__}
                self.observer.database.record_operational_alert(
                    'warning', 'forecast_evaluation', f'{type(exc).__name__}: {exc}', utc_now())
        # Fresh events are enriched during ingestion. Historical upgrades can wait
        # until the time-sensitive execution and measurement work has finished.
        report_stage('company_enrichment')
        try:
            if defer_history(self.paper_trial, result.get('prospective_trial') or {}, utc_now()):
                result['intelligence'] = {'status': 'deferred_opening'}
            else:
                result["intelligence"] = self.observer.enrich_existing(limit=HISTORICAL_ENRICHMENT_BATCH)
        except Exception as exc:
            result["intelligence"] = {"status": "error", "error": type(exc).__name__}
            self.observer.database.record_operational_alert(
                'warning', 'company_enrichment', f'{type(exc).__name__}: {exc}', utc_now(),
            )
        if self.distribution_refresh:
            try:
                result['distributions'] = self.distribution_refresh(self.paper_trial)
            except Exception as exc:
                result['distributions'] = {'status': 'unavailable', 'error': type(exc).__name__}
        step = result.get('prospective_trial', {})
        if self.shadow_refresh and step.get('status') == 'waiting_market_open':
            try:
                update = self.shadow_refresh(step['next_open'])
                if update['status'] == 'recorded':
                    self.last_shadow = update
                result['shadow_status'] = update['status']
            except Exception as exc:
                result['shadow_status'] = 'unavailable'
                result['shadow_error'] = type(exc).__name__
        if self.last_shadow:
            result['cross_market'] = self.last_shadow
        if self.news_refresh:
            try:
                result['tagged_news'] = self.news_refresh()
            except Exception as exc:
                result['tagged_news'] = dict(status='unavailable',error=type(exc).__name__)
        if self.inventory_refresh:
            try:
                result['inventory'] = self.inventory_refresh()
            except Exception as exc:
                result['inventory'] = dict(status='unavailable',error=type(exc).__name__)
        if self.sector_volume_refresh:
            try:
                result['sector_volume'] = self.sector_volume_refresh()
            except Exception as exc:
                result['sector_volume'] = dict(status='unavailable', error=type(exc).__name__)
        if self.dollar_refresh:
            try:
                result['dollar'] = self.dollar_refresh()
            except Exception as exc:
                result['dollar'] = dict(status='unavailable',error=type(exc).__name__)
        if self.leadership_refresh:
            try:
                result['leadership'] = self.leadership_refresh()
            except Exception as exc:
                result['leadership'] = dict(status='unavailable',error=type(exc).__name__)
        report_stage('cycle_complete')
        return result

    def serve(self, poll_seconds: int) -> None:
        last_opening = None
        while True:
            started = time.monotonic()
            result = self.run_once()
            step = result.get('prospective_trial') or {}
            delay = poll_seconds
            if self.paper_trial and step.get('status') not in {
                    None, 'not_armed', 'completed', 'stopped', 'error', 'another_cycle_running'}:
                if step.get('status') == 'waiting_market_open':
                    stamp = step.get('next_open')
                    last_opening = parse_timestamp(stamp) if isinstance(stamp, str) else None
                else:
                    # Set only after the trial validates the broker clock and calendar.
                    last_opening = getattr(self.paper_trial, '_session_open', None) or last_opening
                elapsed = time.monotonic()-started
                delay = opening_delay(poll_seconds, elapsed, utc_now(), last_opening,
                                      self.paper_trial.plan['entry_window_end_minutes_after_open'])
                result['cadence'] = dict(cycle_seconds=round(elapsed, 3), sleep_seconds=round(delay, 3))
            print(json.dumps(result, default=str), flush=True)
            if self.paper_trial and step.get('status') == 'waiting_market_open':
                wait_for_poll(delay)
            else:
                time.sleep(delay)
