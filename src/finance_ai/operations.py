from __future__ import annotations

from datetime import datetime
from pathlib import Path
from contextlib import closing
import hashlib
import sqlite3

from .timeutils import ensure_utc, utc_now


def backup_database(source: Path, destination_dir: Path, observed_at: datetime) -> dict:
    ensure_utc(observed_at)
    destination_dir.mkdir(parents=True, exist_ok=True)
    target = destination_dir / f"rapid-events-{observed_at.strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
    with closing(sqlite3.connect(source)) as source_db, closing(sqlite3.connect(target)) as target_db:
        source_db.backup(target_db)
        integrity = target_db.execute("PRAGMA integrity_check").fetchone()[0]
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if integrity != "ok":
        target.unlink(missing_ok=True)
        raise RuntimeError(f"backup integrity check failed: {integrity}")
    return {"path": str(target), "sha256": digest, "integrity": integrity}


def operational_health(database) -> dict:
    rows = database.dashboard_rows()
    providers_ok = bool(rows["health"]) and all(row["status"] == "ok" for row in rows["health"])
    frozen = bool(rows["execution_control"] and rows["execution_control"][0]["frozen"])
    return {"status": "degraded" if frozen or not providers_ok else "ok",
            "providers_ok": providers_ok, "execution_frozen": frozen,
            "pending_reactions": len(database.due_reactions(utc_now()))}


def supervise(database) -> dict:
    health = operational_health(database)
    now = utc_now()
    if not health["providers_ok"]:
        database.record_operational_alert("error", "providers", "one or more official providers are unhealthy", now)
    if health["execution_frozen"]:
        database.record_operational_alert("critical", "paper_execution", "execution is frozen", now)
    if health["pending_reactions"] > 500:
        database.record_operational_alert("warning", "reactions", "reaction backlog exceeds 500", now)
    return health
