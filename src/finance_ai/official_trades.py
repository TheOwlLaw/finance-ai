"""Public-disclosure review rules; scores are priorities, never guilt probabilities."""
from datetime import date, datetime, timezone
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

RULE_VERSION = "public-trades-v1"


@contextmanager
def connection(path):
    conn = sqlite3.connect(path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def validate_records(payload: bytes) -> list[dict]:
    if len(payload) > 2_000_000:
        raise ValueError("Import must be smaller than 2 MB.")
    try:
        records = json.loads(payload)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("Upload a UTF-8 JSON array.") from exc
    if not isinstance(records, list) or not 1 <= len(records) <= 2000:
        raise ValueError("Provide an array containing 1–2,000 disclosures.")
    today = datetime.now(timezone.utc).date()
    for index, row in enumerate(records, 1):
        try:
            if not isinstance(row, dict):
                raise ValueError("Each disclosure must be an object.")
            for key in ("id", "official", "office", "owner", "relationship", "symbol", "action", "source_url"):
                if not isinstance(row.get(key), str) or not row[key].strip() or len(row[key]) > 1000:
                    raise ValueError(f"Missing or invalid {key}.")
            if row["action"] not in ("purchase", "sale", "exchange"):
                raise ValueError("Action must be purchase, sale, or exchange.")
            for key in ("trade_date", "disclosed_date"):
                if date.fromisoformat(row[key]) > today:
                    raise ValueError(f"{key} cannot be in the future.")
                row[key] = date.fromisoformat(row[key]).isoformat()
            if row["disclosed_date"] < row["trade_date"]:
                raise ValueError("Disclosure cannot precede the trade.")
            for key in ("amount_low", "amount_high"):
                if type(row.get(key)) is not int or row[key] < 0:
                    raise ValueError("Amount bounds must be nonnegative whole USD amounts.")
            if row["amount_high"] < row["amount_low"]:
                raise ValueError("Amount bounds are reversed.")
            urls = [row["source_url"]]
            if row["relationship"] != "self":
                urls.append(row["relationship_source_url"])
            elif row["owner"] != row["official"]:
                raise ValueError("Self ownership requires the owner to match the official.")
            event = row.get("event")
            if event is not None:
                if not isinstance(event, dict) or not isinstance(event.get("title"), str) or not event["title"].strip():
                    raise ValueError("Event needs a title, date, matching symbol, and source_url.")
                if date.fromisoformat(event["date"]) > today or event["symbol"].upper() != row["symbol"].upper():
                    raise ValueError("Event must be historical and match the traded symbol.")
                event["date"] = date.fromisoformat(event["date"]).isoformat()
                urls.append(event["source_url"])
            for url in urls:
                parsed = urlsplit(url)
                if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                    raise ValueError("Evidence links must be HTTPS URLs without credentials.")
            row["symbol"] = row["symbol"].strip().upper()
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"Disclosure {index}: {exc}") from exc
    ids = [row["id"] for row in records]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate disclosure IDs in import.")
    return records


class TradeMonitor:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with connection(path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS disclosures (
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL, imported_at TEXT NOT NULL,
                    sha256 TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY, disclosure_id TEXT NOT NULL,
                    status TEXT NOT NULL, note TEXT NOT NULL, reviewed_at TEXT NOT NULL);
            """)

    def import_records(self, payload: bytes) -> int:
        records = validate_records(payload)
        added = 0
        with connection(self.path) as conn:
            for row in records:
                content = json.dumps(row, sort_keys=True)
                existing = conn.execute("SELECT payload FROM disclosures WHERE id=?", (row["id"],)).fetchone()
                if existing:
                    if existing[0] != content:
                        raise ValueError(f"ID {row['id']} already exists with different data. Use a new ID for amendments.")
                    continue
                conn.execute("INSERT INTO disclosures VALUES (?, ?, ?, ?)",
                             (row["id"], content, datetime.now(timezone.utc).isoformat(),
                              hashlib.sha256(content.encode()).hexdigest()))
                added += 1
        return added

    def rows(self) -> list[dict]:
        with connection(self.path) as conn:
            return [dict(json.loads(payload), imported_at=imported_at, sha256=digest)
                    for payload, imported_at, digest in conn.execute(
                        "SELECT payload, imported_at, sha256 FROM disclosures ORDER BY imported_at DESC")]

    def review(self, disclosure_id: str, status: str, note: str):
        if status not in ("Unreviewed", "Investigating", "Explained", "Escalated"):
            raise ValueError("Invalid review status.")
        with connection(self.path) as conn:
            if not conn.execute("SELECT 1 FROM disclosures WHERE id=?", (disclosure_id,)).fetchone():
                raise ValueError("Unknown disclosure.")
            conn.execute("INSERT INTO reviews(disclosure_id,status,note,reviewed_at) VALUES(?,?,?,?)",
                         (disclosure_id, status, note, datetime.now(timezone.utc).isoformat()))

    def reviews(self) -> list[dict]:
        with connection(self.path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(row) for row in conn.execute("SELECT * FROM reviews ORDER BY id DESC")]


def assess(row: dict, records: list[dict]) -> dict:
    trade = date.fromisoformat(row["trade_date"])
    lag = (date.fromisoformat(row["disclosed_date"]) - trade).days
    flags = []
    score = 0
    event = row.get("event")
    if event and 0 <= (date.fromisoformat(event["date"]) - trade).days <= 14:
        flags.append("Trade within 14 days before/on a linked event; date-only timing does not establish access or intent.")
        score += 35
    if row["amount_low"] >= 100_000:
        flags.append("Disclosed lower bound is at least $100,000; wealth and portfolio context are unavailable.")
        score += 15
    if lag > 45:
        flags.append("Disclosure delay exceeds 45 days; this is a review threshold, not a legal deadline determination.")
        score += 15
    peers = [other for other in records if other["official"] == row["official"]
             and other["owner"] == row["owner"] and other["symbol"] == row["symbol"]
             and 0 <= (trade - date.fromisoformat(other["trade_date"])).days <= 30]
    if len(peers) >= 3:
        flags.append("At least three imported trades by this owner in this security within the trailing 30 days; amendments may inflate counts.")
        score += 20
    return {"score": score, "priority": "Elevated" if score >= 50 else "Review" if score else "No rule triggered",
            "flags": flags, "disclosure_lag_days": lag, "rule_version": RULE_VERSION,
            "missing_context": "No verified access to nonpublic information, portfolio baseline, profit analysis, or independent source verification."
                               + (" No linked event supplied." if not event else " Event relevance was supplied by the importer.")}


EXAMPLE = [{"id": "FICTIONAL-001", "official": "Example official (fictional)", "office": "Example public office",
            "owner": "Example official (fictional)", "relationship": "self", "symbol": "DEMO",
            "action": "purchase", "trade_date": "2026-01-05", "disclosed_date": "2026-03-01",
            "amount_low": 100001, "amount_high": 250000, "source_url": "https://example.org/fictional-disclosure",
            "event": {"title": "Fictional agency announcement", "date": "2026-01-12", "symbol": "DEMO",
                      "source_url": "https://example.org/fictional-event"}}]
