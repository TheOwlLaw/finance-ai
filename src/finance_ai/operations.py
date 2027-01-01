from __future__ import annotations

from datetime import datetime
from pathlib import Path
from contextlib import closing
import hashlib
import os
import shutil
from tempfile import TemporaryDirectory
import sqlite3

from .timeutils import ensure_utc, utc_now


def backup_database(source: Path, destination_dir: Path, observed_at: datetime) -> dict:
    ensure_utc(observed_at)
    destination_dir.mkdir(parents=True, exist_ok=True)
    target = destination_dir / f"rapid-events-{observed_at.strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
    # Reserve room for the active ledger and never expose a partial backup.
    if shutil.disk_usage(destination_dir).free < source.stat().st_size + 256*1024**2:
        raise OSError("Insufficient space for a backup and 256 MiB of working space")
    with TemporaryDirectory(dir=destination_dir) as folder:
        staged = Path(folder)/target.name
        with closing(sqlite3.connect(source)) as source_db, closing(sqlite3.connect(staged)) as target_db:
            source_db.backup(target_db)
            integrity = target_db.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"backup integrity check failed: {integrity}")
        checksum = hashlib.sha256()
        with staged.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024**2), b""):
                checksum.update(chunk)
        digest = checksum.hexdigest()
        if os.name=="nt":
            staged.rename(target)
        else:
            os.link(staged,target)
    return {"path": str(target), "sha256": digest, "integrity": integrity}


def operational_health(database) -> dict:
    # Use the pilot's exact provider check, including active feeds with no completed poll.
    providers_ok = database.providers_healthy()
    frozen = database.execution_frozen()
    return {"status": "degraded" if frozen or not providers_ok else "ok",
            "providers_ok": providers_ok, "execution_frozen": frozen,
            "pending_reactions": database.due_reaction_count(utc_now())}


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
