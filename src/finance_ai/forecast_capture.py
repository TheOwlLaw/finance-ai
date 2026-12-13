"""Evaluate archived forecasts with synchronized post-decision minute closes."""
from __future__ import annotations

from datetime import datetime, timedelta
import hashlib
import json

from .evaluation import evaluate_relative_return
from .timeutils import ensure_utc, isoformat, parse_timestamp, utc_now


def forecast_bar_times(as_of: datetime, created_at: datetime, horizon_seconds: int) -> tuple[datetime, datetime]:
    if horizon_seconds <= 0 or horizon_seconds % 60:
        raise ValueError("minute evaluation requires a positive whole-minute horizon")
    available = max(ensure_utc(as_of), ensure_utc(created_at))
    # Entry is the close of the first FULL minute starting after archival.
    # We never trade at a quote already known before the forecast existed.
    entry = available.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return entry, entry + timedelta(seconds=horizon_seconds)


def paired_minute_score(prediction: dict, security_bars: list[dict], benchmark_bars: list[dict],
                        cost_bps: float = 10, materiality_bps: float = 5) -> dict | None:
    entry, exit = forecast_bar_times(parse_timestamp(prediction['as_of']),
                                     parse_timestamp(prediction['created_at']), prediction['horizon_seconds'])

    def closes(bars):
        result = {}
        for bar in bars:
            stamp = parse_timestamp(bar.get('t'))
            if stamp in (entry, exit):
                if stamp in result:
                    raise ValueError("duplicate minute bar")
                result[stamp] = float(bar['c'])
        return result

    security, benchmark = closes(security_bars), closes(benchmark_bars)
    if any(stamp not in security or stamp not in benchmark for stamp in (entry, exit)):
        return None
    score = evaluate_relative_return(prediction['label'], security[entry], security[exit],
                                      benchmark[entry], benchmark[exit], cost_bps, materiality_bps)
    return {**score, "entry_bar": isoformat(entry), "exit_bar": isoformat(exit),
            "entry_price_time": isoformat(entry + timedelta(minutes=1)),
            "exit_price_time": isoformat(exit + timedelta(minutes=1))}


class ForecastOutcomeCollector:
    METHOD = 'post-archive-minute-close-v1'

    def __init__(self, database, market_data, benchmark='SPY', cost_bps=10, materiality_bps=5):
        evaluate_relative_return('LONG_CANDIDATE', 1, 1, 1, 1, cost_bps, materiality_bps)
        self.database, self.market_data = database, market_data
        self.benchmark, self.cost_bps, self.materiality_bps = benchmark, cost_bps, materiality_bps
        policy = {'method': self.METHOD, 'benchmark': benchmark, 'cost_bps': cost_bps,
                  'materiality_bps': materiality_bps, 'feed': market_data.feed}
        self.policy = policy
        self.policy_hash = hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()

    def collect(self, now: datetime | None = None, limit: int = 10) -> dict:
        current = ensure_utc(now or utc_now())
        with self.database.connect() as connection:
            rows = connection.execute(
                """SELECT p.* FROM predictions p
                   LEFT JOIN forecast_pair_evaluations x ON x.prediction_id=p.id AND x.policy_hash=?
                   WHERE p.label IN ('LONG_CANDIDATE','SHORT_CANDIDATE') AND p.symbol IS NOT NULL
                     AND (x.status IS NULL OR (x.status IN ('missing_bars','error') AND x.attempted_at<?))
                     AND julianday(p.as_of)+(p.horizon_seconds+1080)/86400.0<=julianday(?)
                   ORDER BY x.attempted_at,p.id LIMIT ?""",
                (self.policy_hash, isoformat(current-timedelta(hours=1)), isoformat(current), limit),
            ).fetchall()
        totals = {'evaluated': 0, 'missing_bars': 0, 'error': 0, 'unsupported_horizon': 0, 'not_due': 0}
        for row in rows:
            prediction = dict(row)
            evidence = {'prediction': prediction, 'policy': self.policy, 'captured_at': isoformat(current)}
            score = None
            try:
                entry, exit = forecast_bar_times(parse_timestamp(row['as_of']), parse_timestamp(row['created_at']),
                                                 row['horizon_seconds'])
            except ValueError:
                status = 'unsupported_horizon'
            else:
                # 15 minutes lets delayed data settle; a minute close is unavailable
                # until a minute after its bar timestamp. Closed-session gaps stay missing.
                if current < exit + timedelta(minutes=16):
                    totals['not_due'] += 1
                    continue
                try:
                    def fetch(symbol):
                        return (self.market_data.minute_bars(symbol, isoformat(entry), isoformat(entry + timedelta(minutes=1))) +
                                self.market_data.minute_bars(symbol, isoformat(exit), isoformat(exit + timedelta(minutes=1))))
                    # API end is inclusive, so retain only the requested minute
                    # from each window to avoid duplicate adjacent endpoint bars.
                    def endpoints(symbol):
                        result = {}
                        for bar in fetch(symbol):
                            stamp = parse_timestamp(bar.get('t'))
                            if stamp in (entry, exit):
                                if stamp in result and result[stamp] != bar:
                                    raise ValueError('conflicting endpoint bars')
                                result[stamp] = bar
                        return list(result.values())
                    security = endpoints(row['symbol'])
                    benchmark = (security if row['symbol'] == self.benchmark else
                                 endpoints(self.benchmark))
                    evidence.update(security_bars=security, benchmark_bars=benchmark)
                    score = paired_minute_score(prediction, security, benchmark, self.cost_bps, self.materiality_bps)
                    status = 'evaluated' if score else 'missing_bars'
                except Exception as exc:
                    evidence['error_type'] = type(exc).__name__
                    status = 'error'
            totals[status] += 1
            raw = json.dumps(evidence, sort_keys=True, allow_nan=False)
            with self.database.connect() as connection:
                connection.execute(
                    """INSERT OR IGNORE INTO forecast_pair_attempts
                       (prediction_id,policy_hash,attempted_at,status,manifest_hash,evidence_json)
                       VALUES (?,?,?,?,?,?)""",
                    (row['id'], self.policy_hash, isoformat(current), status,
                     hashlib.sha256(raw.encode()).hexdigest(), raw),
                )
                connection.execute(
                    """INSERT INTO forecast_pair_evaluations
                       (prediction_id,policy_hash,attempted_at,status,manifest_hash,evidence_json,score_json)
                       VALUES (?,?,?,?,?,?,?) ON CONFLICT(prediction_id,policy_hash) DO UPDATE SET
                       attempted_at=excluded.attempted_at,status=excluded.status,manifest_hash=excluded.manifest_hash,
                       evidence_json=excluded.evidence_json,score_json=excluded.score_json
                       WHERE forecast_pair_evaluations.status!='evaluated'""",
                    (row['id'], self.policy_hash, isoformat(current), status, hashlib.sha256(raw.encode()).hexdigest(),
                     raw, json.dumps(score, allow_nan=False) if score else None),
                )
        return totals

    def summary(self) -> dict:
        with self.database.connect() as connection:
            rows = connection.execute('SELECT status,score_json FROM forecast_pair_evaluations WHERE policy_hash=?',
                                      (self.policy_hash,)).fetchall()
        counts = {}
        scores = []
        for row in rows:
            counts[row['status']] = counts.get(row['status'], 0) + 1
            if row['status'] == 'evaluated':
                scores.append(json.loads(row['score_json']))
        return {'policy': self.policy, 'coverage': counts, 'evaluated_predictions': len(scores),
                'mean_net_excess_return': (sum(x['net_excess_return'] for x in scores)/len(scores) if scores else None),
                'note': 'Event study after archival; overlapping forecasts are not portfolio returns.'}
