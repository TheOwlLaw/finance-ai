from __future__ import annotations

import time
import json

from .operations import supervise
from .timeutils import utc_now


class ContinuousRuntime:
    """One restart-safe cycle for ingestion, supervision, and paper-only automation."""

    def __init__(self, observer, executor=None, pilot=None, performance_tracker=None, forecast_collector=None, paper_trial=None) -> None:
        self.observer = observer
        self.executor = executor
        self.pilot = pilot
        self.performance_tracker = performance_tracker
        self.forecast_collector = forecast_collector
        self.paper_trial = paper_trial

    def run_once(self) -> dict:
        result = {"observer": self.observer.run_once(force=False)}
        result["intelligence"] = self.observer.enrich_existing()
        result["analytics"] = self.observer.database.refresh_decision_analytics(utc_now())
        result["analytics"]["shadow_outcomes"] = self.observer.database.refresh_shadow_outcomes(utc_now())
        result["analytics"]["prediction_outcomes"] = self.observer.database.refresh_prediction_outcomes(utc_now())
        result["health"] = supervise(self.observer.database)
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
            try:
                result['prospective_trial']=self.paper_trial.run_once()
            except Exception as exc:
                if isinstance(exc,ValueError):
                    self.observer.database.set_execution_frozen(True,'prospective trial integrity failure')
                self.observer.database.record_operational_alert(
                    'error','prospective_trial',f'{type(exc).__name__}: {exc}',utc_now())
                result['prospective_trial']={'status':'error','error':type(exc).__name__}
        if self.performance_tracker:
            try:
                report = self.performance_tracker.refresh(max_age_seconds=3600)
                result["performance"] = {key: value for key, value in report.items() if key != "series"}
            except Exception as exc:
                # Measurement availability is separate from execution reconciliation.
                result["performance"] = {"status": "error", "error": type(exc).__name__}
                self.observer.database.record_operational_alert(
                    "warning", "paper_performance", f"{type(exc).__name__}: {exc}", utc_now())
        if self.forecast_collector:
            try:
                result['forecast_evaluation'] = self.forecast_collector.collect()
            except Exception as exc:
                result['forecast_evaluation'] = {'status': 'error', 'error': type(exc).__name__}
                self.observer.database.record_operational_alert(
                    'warning', 'forecast_evaluation', f'{type(exc).__name__}: {exc}', utc_now())
        return result

    def serve(self, poll_seconds: int) -> None:
        while True:
            print(json.dumps(self.run_once(), default=str), flush=True)
            time.sleep(poll_seconds)
