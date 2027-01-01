"""Save the first verified measurement for each fixed forecast."""
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
from time import sleep

from analysis import leader_lag_forward, truce_forecast, late_targets, late_target_study, late_target_sector
from finance_ai.afternoon_breadth import load, store
from finance_ai.forecast_outcomes import FORECASTS, archive, outcome, validate
from finance_ai.timeutils import parse_timestamp, utc_now


def publish(path, record):
    """Expose a complete record once, even when two scoring jobs race."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        staged = Path(folder)/path.name
        store(staged, record)
        with staged.open("r+b") as stream:
            os.fsync(stream.fileno())
        if load(staged) != record:
            raise ValueError("Forecast write mismatch")
        try:
            # Windows rename refuses to overwrite. POSIX rename would replace.
            if os.name == "nt":
                staged.rename(path)
            else:
                os.link(staged, path)
        except FileExistsError:
            # The caller independently validates the winning record.
            pass


def refresh(root, key, now, check):
    prior = outcome(root, key, now)
    if prior is not None:
        return "scored"
    if now < parse_timestamp(FORECASTS[key][1]):
        return "pending"
    record = dict(key=key, **check())
    validate(key, record, utc_now())
    path = archive(root, key)
    publish(path, record)
    if outcome(root, key, utc_now()) is None:
        raise ValueError("Forecast publication missing")
    return "scored"


def cycle():
    states = {}
    for key, check in (("fxi", truce_forecast.check), ("lag", leader_lag_forward.check),
                       ("targets", late_targets.check)):
        try:
            states[key] = refresh(Path.cwd(), key, utc_now(), check)
        except Exception as exc:
            states[key] = type(exc).__name__
    try:
        report = late_target_study.report(Path.cwd(), publish)
        counts = report["counts"]
        finished = sum(counts.get(k,0) for k in ("scored","missed","no_match")) == 21
    except Exception as exc:
        report, finished = type(exc).__name__, False
    # Score benchmarks independently so unavailable sector bars never suppress a call.
    try:
        rows = late_target_sector.report(Path.cwd(), publish)
        missing = {r["session"]: r["status"] for r in rows if r["status"] != "scored"}
        sectors = dict(scored=len(rows)-len(missing), retry=missing)
        finished = finished and not missing and len(rows) == report["counts"].get("scored", 0) + 1
    except Exception as exc:
        sectors, finished = type(exc).__name__, False
    try:
        from analysis.late_target_timing import report as timing_report
        timing = timing_report(Path.cwd(), publish)
        finished = finished and all(r["status"] in ("scored", "missed", "no_match") for r in timing)
    except Exception as exc:
        print("Timing comparison", type(exc).__name__, flush=True)
        finished = False
    print(utc_now().isoformat(), states, report, sectors, flush=True)
    return finished and all(v == "scored" for v in states.values())


def refresh_all():
    now = utc_now()
    if os.name == "nt" and now < parse_timestamp("2027-04-02T00:00Z"):
        try:
            from analysis.selector_forward import check as check_selector
            check_selector(Path.cwd(),now,True)
        except Exception as exc:
            print(now.isoformat(), "selector", type(exc).__name__, flush=True)
    if os.name == "nt":
        try:
            from analysis.ownership_recovery import recover
            recovered = recover(now)
            if any(v != "no action" for v in recovered.values()):
                print(now.isoformat(), "ownership recovery", recovered, flush=True)
        except Exception as exc:
            print(now.isoformat(), "ownership recovery", type(exc).__name__, flush=True)
    if os.name == "nt" and now < parse_timestamp("2027-02-04T00:00:00Z"):
        try:
            from analysis.late_purchases import report as late_report
            late_report(Path.cwd(), True)
            from analysis.late_purchase_quotes import review as quote_review, Settings
            quote_review(Path.cwd(), Settings.from_env().database_path, True)
        except Exception as exc:
            print(now.isoformat(), "late purchases", type(exc).__name__, flush=True)
        try:
            from analysis.late_purchase_sectors import report as sector_purchases
            from finance_ai.config import Settings as SectorSettings
            sector_purchases(Path.cwd(), SectorSettings.from_env().database_path, True)
        except Exception as exc:
            print(now.isoformat(), "purchase sectors", type(exc).__name__, flush=True)
    if os.name == "nt":
        try:
            from finance_ai.trial_fill_sip import refresh as refresh_fills
            refresh_fills(Path.cwd())
        except Exception as exc:
            print(now.isoformat(), "SIP fill comparison", type(exc).__name__, flush=True)
        try:
            from finance_ai.trial_qqq import refresh as refresh_qqq
            refresh_qqq(Path.cwd())
        except Exception as exc:
            print(now.isoformat(), "QQQ reference", type(exc).__name__, flush=True)
    # Allow a week to retrieve missing prices. Session registration still
    # closes before each open, even when the scorer resumes after downtime.
    try:
        from finance_ai.dbc_range_report import refresh as range_refresh
        range_refresh(Path.cwd())
    except Exception as exc:
        print(now.isoformat(), "DBC range", type(exc).__name__, flush=True)
    if os.name == "nt":
        try:
            from analysis.tagged_outcome import report as paired_news
            from finance_ai.config import Settings as NewsSettings
            paired_news(Path.cwd(),NewsSettings.from_env().database_path,True)
        except Exception as exc:
            print(now.isoformat(), "paired ticker news", type(exc).__name__, flush=True)
        try:
            from analysis.headline_outcome import report as broad_news
            broad_news(Path.cwd(),True)
        except Exception as exc:
            print(now.isoformat(), "company mentions", type(exc).__name__, flush=True)
        try:
            from datetime import timedelta
            from analysis.praise_forward import report as praise_report, Settings as PraiseSettings, STOP
            if now < STOP + timedelta(days=7):
                praise_report(Path.cwd(),PraiseSettings.from_env().database_path,True)
        except Exception as exc:
            print(now.isoformat(), "executive praise", type(exc).__name__, flush=True)
        try:
            from analysis.praise_independent import report as independent_praise
            if now < STOP + timedelta(days=7):
                independent_praise(Path.cwd(),PraiseSettings.from_env().database_path,True)
        except Exception as exc:
            print(now.isoformat(), "independent praise", type(exc).__name__, flush=True)
    done = now >= parse_timestamp("2027-02-04T00:00:00Z") or cycle()
    try:
        from analysis.trio_forward import snapshot
        result = snapshot(Path.cwd(), now, publish)
        print(now.isoformat(), "trio", result, flush=True)
        return done and result["status"] == "complete"
    except Exception as exc:
        print(now.isoformat(), "trio", type(exc).__name__, flush=True)
        return False


if __name__ == "__main__":
    while True:
        finished = refresh_all()
        if os.name == "nt":
            if (Path.cwd()/"research_runs/disclosed-purchases-v1/20261229T07Z.json").exists():
                try:
                    from analysis.disclosed_outcome import report as initial_report
                    initial_report(Path.cwd(),True)
                    if (Path.cwd()/"research_runs/disclosed-outcome-v1/peers.json").exists():
                        from analysis.disclosed_sectors import report as sector_report
                        sector_report(Path.cwd(),True)
                except Exception as exc:
                    print(utc_now().isoformat(), "initial purchase test", type(exc).__name__, flush=True)
            try:
                from analysis.disclosed_purchases import hourly as disclosed_hourly
                disclosed_hourly(Path.cwd(),utc_now())
            except Exception as exc:
                print(utc_now().isoformat(), "additional purchase search", type(exc).__name__, flush=True)
            try:
                from analysis.purchase_search import hourly
                status = hourly(Path.cwd(), utc_now())
                if status == "captured":
                    print(utc_now().isoformat(), "paired purchase searches saved", flush=True)
            except Exception as exc:
                print(utc_now().isoformat(), "purchase search", type(exc).__name__, flush=True)
        if finished or "--watch" not in sys.argv or utc_now() >= parse_timestamp("2027-04-02T00:00:00Z"):
            break
        sleep(300)
