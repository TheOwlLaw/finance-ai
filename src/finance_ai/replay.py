from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json

from .timeutils import ensure_utc


@dataclass(frozen=True)
class ReplayConfig:
    as_of: datetime
    latency_seconds: int
    exit_horizon_seconds: int = 3600
    round_trip_slippage_bps: float = 10.0

    def __post_init__(self) -> None:
        ensure_utc(self.as_of)
        if self.latency_seconds <= 0:
            raise ValueError("replay latency must be positive")
        if self.exit_horizon_seconds <= self.latency_seconds:
            raise ValueError("exit horizon must follow simulated entry")
        if self.round_trip_slippage_bps < 0:
            raise ValueError("slippage cannot be negative")


class HistoricalEventReplay:
    def __init__(self, database) -> None:
        self.database = database

    def run(self, config: ReplayConfig) -> dict:
        dataset = self.database.replay_dataset(config.as_of)
        dataset_json = json.dumps(dataset, sort_keys=True, separators=(",", ":"))
        dataset_hash = hashlib.sha256(dataset_json.encode()).hexdigest()
        config_data = {**asdict(config), "as_of": config.as_of.isoformat()}
        manifest_hash = hashlib.sha256(json.dumps(
            {"config": config_data, "dataset_hash": dataset_hash}, sort_keys=True
        ).encode()).hexdigest()
        results = [self._simulate(item, config) for item in dataset]
        run_id = self.database.store_replay(manifest_hash, config.as_of, config_data, dataset_hash, results)
        supported = [item for item in results if item["status"] == "supported"]
        return {
            "run_id": run_id, "manifest_hash": manifest_hash, "dataset_hash": dataset_hash,
            "supported": len(supported), "unsupported": len(results) - len(supported),
            "mean_net_return": (sum(item["net_return"] for item in supported) / len(supported)) if supported else None,
        }

    @staticmethod
    def _simulate(item: dict, config: ReplayConfig) -> dict:
        result = {"event_id": item["event_id"], "symbol": item["symbol"], "label": item["label"],
                  "exit_horizon_seconds": config.exit_horizon_seconds}
        reactions = item["reactions"]
        entries = [row for row in reactions if int(row["horizon_seconds"]) >= config.latency_seconds]
        exits = [row for row in reactions if int(row["horizon_seconds"]) == config.exit_horizon_seconds]
        if not entries or not exits:
            return {**result, "status": "unsupported", "reason": "required reaction snapshots are unavailable"}
        entry, exit_row = entries[0], exits[0]
        if int(entry["horizon_seconds"]) >= config.exit_horizon_seconds:
            return {**result, "status": "unsupported", "reason": "no entry snapshot before exit"}
        direction = 1 if item["label"] == "LONG_CANDIDATE" else -1
        gross = direction * (float(exit_row["price"]) / float(entry["price"]) - 1)
        net = gross - config.round_trip_slippage_bps / 10_000
        return {**result, "status": "supported", "reason": None,
                "entry_horizon_seconds": int(entry["horizon_seconds"]), "entry_price": float(entry["price"]),
                "exit_price": float(exit_row["price"]), "gross_return": gross, "net_return": net}
