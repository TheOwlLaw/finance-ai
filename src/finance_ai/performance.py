"""Paper account comparison with a dated, adjusted buy-and-hold benchmark."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from zoneinfo import ZoneInfo

from .timeutils import parse_timestamp, utc_now

NY = ZoneInfo("America/New_York")


def daily_account_comparison(history: dict, bars: list[dict], activities: list[dict],
                             as_of: datetime, benchmark: str = "SPY") -> dict:
    """Only compare completed, contiguous account observations without transfers.

    Account equity includes idle cash and simulated execution costs. Adjusted
    benchmark closes approximate reinvested distributions. No annualization or
    significance claim is made from a short paper sample.
    """
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone aware")
    stamps, equities = history.get("timestamp", []), history.get("equity", [])
    if len(stamps) != len(equities):
        raise ValueError("portfolio history arrays differ in length")
    today = as_of.astimezone(NY).date()
    equity_by_day = {}
    for stamp, equity in zip(stamps, equities):
        timestamp = datetime.fromtimestamp(stamp, timezone.utc)
        day = timestamp.astimezone(NY).date().isoformat()
        if timestamp >= as_of or day >= today.isoformat():
            continue
        if day in equity_by_day:
            raise ValueError("duplicate account date")
        if equity is None or not math.isfinite(float(equity)) or float(equity) <= 0:
            raise ValueError("account equity must be finite and positive")
        equity_by_day[day] = float(equity)
    close_by_day = {}
    benchmark_days = set()
    for bar in bars:
        stamp = parse_timestamp(bar.get("t"))
        if stamp is None:
            raise ValueError("benchmark bar lacks timestamp")
        day = stamp.astimezone(NY).date().isoformat()
        if day < today.isoformat():
            benchmark_days.add(day)
        if day not in equity_by_day:
            continue
        price = float(bar["c"])
        if not math.isfinite(price) or price <= 0 or day in close_by_day:
            raise ValueError("invalid or duplicate benchmark close")
        close_by_day[day] = price
    dates = sorted(equity_by_day)
    missing = [day for day in dates if day not in close_by_day]
    missing_equity = sorted(day for day in benchmark_days
                            if dates and dates[0] <= day <= dates[-1] and day not in equity_by_day)
    # Conservatively reject every non-fill activity. This may include dividends
    # and fees, but never quietly mislabels a transfer as investment profit.
    unsupported = sorted({str(item.get("activity_type", "UNKNOWN")) for item in activities
                          if item.get("activity_type") != "FILL"})
    result = {"benchmark": benchmark, "valuation": "completed daily sessions",
              "scope": "whole_paper_account_including_idle_cash",
              "interpretation": "Account benchmark comparison only; excess return does not attribute performance to a predictor or establish a trading edge.",
              "benchmark_adjustment": "all", "sessions": len(dates),
              "start_date": dates[0] if dates else None, "end_date": dates[-1] if dates else None,
              "missing_benchmark_dates": missing, "unsupported_activity_types": unsupported,
              "missing_account_dates": missing_equity,
              "account_return": None, "benchmark_return": None, "excess_return": None,
              "account_max_drawdown": None, "benchmark_max_drawdown": None,
              "series": [], "status": "insufficient_data"}
    if unsupported:
        result['status'] = 'cashflow_review_required'
        return result
    if missing:
        result['status'] = 'missing_benchmark_data'
        return result
    if missing_equity:
        result['status'] = 'missing_account_data'
        return result
    if len(dates) < 2:
        return result
    base_equity, base_price = equity_by_day[dates[0]], close_by_day[dates[0]]
    account_peak = benchmark_peak = 1.0
    account_dd = benchmark_dd = 0.0
    for day in dates:
        account_index = equity_by_day[day] / base_equity
        benchmark_index = close_by_day[day] / base_price
        account_peak = max(account_peak, account_index)
        benchmark_peak = max(benchmark_peak, benchmark_index)
        account_dd = min(account_dd, account_index / account_peak - 1)
        benchmark_dd = min(benchmark_dd, benchmark_index / benchmark_peak - 1)
        result['series'].append({"date": day, "equity": equity_by_day[day],
                                 "account_index": account_index, "benchmark_index": benchmark_index})
    account_return, benchmark_return = account_index - 1, benchmark_index - 1
    result.update(status='measured', account_return=account_return, benchmark_return=benchmark_return,
                  excess_return=account_return - benchmark_return,
                  account_max_drawdown=account_dd, benchmark_max_drawdown=benchmark_dd)
    return result


class PaperPerformanceTracker:
    """Read-only broker/data calls, with immutable local evidence for each run."""

    def __init__(self, database, broker, market_data, benchmark: str = "SPY"):
        if broker.BASE_URL != "https://paper-api.alpaca.markets":
            raise ValueError("performance tracker requires the paper broker")
        self.database, self.broker, self.market_data = database, broker, market_data
        self.benchmark = benchmark

    def refresh(self, as_of: datetime | None = None, max_age_seconds: int = 0) -> dict:
        now = as_of or utc_now()
        account = self.broker.account()
        if not account.get('id'):
            raise ValueError("account identity is required")
        # Never combine different or reset paper accounts in one equity series.
        account_hash = hashlib.sha256(str(account['id']).encode()).hexdigest()
        if max_age_seconds > 0:
            with self.database.connect() as connection:
                row = connection.execute(
                    """SELECT captured_at,manifest_hash,report_json FROM paper_performance_runs
                       WHERE account_hash=? AND benchmark=? ORDER BY captured_at DESC LIMIT 1""",
                    (account_hash, self.benchmark),
                ).fetchone()
            if row and timedelta(0) <= now - parse_timestamp(row['captured_at']) < timedelta(seconds=max_age_seconds):
                return {**json.loads(row['report_json']), "manifest_hash": row['manifest_hash'], "cached": True}
        history = self.broker.portfolio_history("1M")
        stamps = history.get('timestamp') or []
        if not stamps:
            raise ValueError("portfolio history is empty")
        first = datetime.fromtimestamp(min(stamps), timezone.utc)
        start = (first.astimezone(NY).replace(hour=0, minute=0, second=0, microsecond=0)).isoformat()
        end = now.isoformat()
        bars = self.market_data.daily_bars(self.benchmark, start, end)
        activities = self.broker.account_activities(start, end)
        report = daily_account_comparison(history, bars, activities, now, self.benchmark)
        report['feed'] = self.market_data.feed
        evidence = {"history": history, "bars": bars, "activities": activities,
                    "account_hash": account_hash,
                    "feed": self.market_data.feed, "benchmark": self.benchmark,
                    "as_of": end, "method": "daily-no-transfers-v1"}
        raw = json.dumps(evidence, sort_keys=True, allow_nan=False)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        with self.database.connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO paper_performance_runs
                   (captured_at,account_hash,benchmark,manifest_hash,evidence_json,report_json)
                   VALUES (?,?,?,?,?,?)""",
                (end, account_hash, self.benchmark, digest, raw, json.dumps(report, allow_nan=False)),
            )
        return {**report, "manifest_hash": digest, "feed": self.market_data.feed}
