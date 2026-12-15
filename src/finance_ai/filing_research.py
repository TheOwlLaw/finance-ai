"""First-observed SEC corporate filing corpus. This module cannot place orders."""
from __future__ import annotations

from datetime import date, timedelta
from contextlib import closing
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time

from .providers.feeds import fetch_bytes
from .timeutils import utc_now


ITEMS = {
    '1.01': 'material_agreement', '1.02': 'agreement_termination', '1.03': 'bankruptcy_receivership',
    '1.05': 'cybersecurity_incident', '2.01': 'acquisition_disposition', '2.02': 'earnings_results',
    '2.03': 'debt_obligation', '2.04': 'debt_acceleration', '2.05': 'exit_disposal_costs',
    '2.06': 'material_impairment', '3.01': 'listing_compliance', '3.02': 'unregistered_equity_sales',
    '4.01': 'auditor_change', '4.02': 'financial_statement_nonreliance', '5.02': 'leadership_compensation',
    '7.01': 'regulation_fd_disclosure', '8.01': 'other_events', '9.01': 'financial_statements_exhibits',
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS corporate_filing_documents (
 accession TEXT PRIMARY KEY, cik TEXT NOT NULL, symbol TEXT NOT NULL, form TEXT NOT NULL,
 filed_on TEXT NOT NULL, accepted_at_reported TEXT, metadata_observed_at TEXT NOT NULL,
 content_observed_at TEXT NOT NULL, document_url TEXT NOT NULL, content_hash TEXT NOT NULL,
 metadata_hash TEXT NOT NULL, raw_path TEXT NOT NULL, items_json TEXT NOT NULL,
 features_json TEXT NOT NULL, text_content TEXT NOT NULL, text_truncated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS corporate_filing_runs (
 id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, completed_at TEXT NOT NULL,
 status TEXT NOT NULL, report_json TEXT NOT NULL
);
"""


class FilingText(HTMLParser):
    """Extract readable document text; scripts, styles, and hidden XBRL are excluded."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'head', 'ix:hidden'):
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'head', 'ix:hidden') and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if not self.depth:
            self.parts.append(data)

    def text(self):
        return ' '.join(' '.join(self.parts).split())


def normalize_cik(value):
    text = str(value)
    if not re.fullmatch(r'\d{1,10}', text) or int(text) <= 0:
        raise ValueError('invalid issuer CIK')
    return text.zfill(10)


def parse_submissions(payload: bytes, issuer: dict, observed_at, lookback_days: int) -> list[dict]:
    """Keep original API time strings; do not treat them as public availability."""
    data = json.loads(payload)
    cik = normalize_cik(issuer['cik'])
    if normalize_cik(data.get('cik', '')) != cik:
        raise ValueError('SEC response CIK does not match the requested issuer')
    tickers = {str(value).upper().replace('-', '.') for value in data.get('tickers', [])}
    if issuer['symbol'].upper().replace('-', '.') not in tickers:
        raise ValueError('configured ticker is not verified by the issuer response')
    recent = data.get('filings', {}).get('recent', {})
    required = ('accessionNumber', 'form', 'filingDate', 'primaryDocument')
    if any(not isinstance(recent.get(key), list) for key in required):
        raise ValueError('SEC recent-filing columns are missing')
    count = len(recent['form'])
    if any(len(recent[key]) != count for key in required):
        raise ValueError('SEC recent-filing columns have inconsistent lengths')
    for key in ('items', 'acceptanceDateTime'):
        if key in recent and (not isinstance(recent[key], list) or len(recent[key]) != count):
            raise ValueError('SEC optional columns have inconsistent lengths')
    rows, seen = [], set()
    for index in range(count):
        form = recent['form'][index]
        if form not in ('8-K', '8-K/A'):
            continue
        filed = date.fromisoformat(recent['filingDate'][index])
        if not observed_at.date() - timedelta(days=lookback_days) <= filed <= observed_at.date():
            continue
        accession = recent['accessionNumber'][index]
        document = recent['primaryDocument'][index]
        if not isinstance(accession, str) or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession):
            raise ValueError('invalid SEC accession')
        if accession in seen:
            raise ValueError('duplicate accession in issuer response')
        seen.add(accession)
        if (not isinstance(document, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+\.(?:htm|html|txt)', document, re.I)
                or '..' in document):
            raise ValueError('unsafe or unsupported primary document path')
        raw_items = recent.get('items', [''] * count)[index] or ''
        items = sorted(set(re.findall(r'\b\d\.\d{2}\b', str(raw_items))))
        rows.append({
            'accession': accession, 'cik': cik, 'symbol': issuer['symbol'].upper(), 'form': form,
            'filed_on': filed.isoformat(),
            'accepted_at_reported': recent.get('acceptanceDateTime', [None] * count)[index],
            'metadata_observed_at': observed_at.isoformat(), 'items': items,
            'features': sorted({ITEMS.get(item, 'unrecognized_item_' + item) for item in items}),
            'document_url': f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{document}",
        })
    return rows


class SecFilingResearch:
    def __init__(self, database, cache_dir: Path, policy: dict, user_agent: str, fetch=fetch_bytes, clock=utc_now):
        self.database, self.cache_dir, self.policy = database, Path(cache_dir), policy
        self.user_agent, self.fetch, self.clock = user_agent, fetch, clock
        issuers = policy.get('issuers', [])
        if not issuers or len(issuers) > 50:
            raise ValueError('filing research needs 1–50 explicitly configured issuers')
        identities = set()
        for issuer in issuers:
            cik = normalize_cik(issuer['cik'])
            if cik in identities or not re.fullmatch(r'[A-Z][A-Z0-9.]{0,9}', issuer['symbol']):
                raise ValueError('duplicate issuer or invalid configured ticker')
            identities.add(cik)
        for field in ('lookback_days', 'max_documents_per_scan', 'poll_seconds', 'max_document_bytes', 'max_text_characters'):
            if not isinstance(policy.get(field), int) or policy[field] <= 0:
                raise ValueError('filing research limits must be positive integers')
        if policy['poll_seconds'] < 300 or not 0.2 <= policy.get('min_request_interval_seconds', 0) <= 60:
            raise ValueError('filing research request cadence is too aggressive')
        self._last_request = None

    def _request(self, url, accept):
        if self._last_request is not None:
            time.sleep(max(0, self.policy['min_request_interval_seconds'] - (time.monotonic() - self._last_request)))
        self._last_request = time.monotonic()
        return self.fetch(url, self.user_agent, timeout=15, attempts=1, accept=accept)

    def _archive(self, payload, suffix):
        digest = hashlib.sha256(payload).hexdigest()
        target = self.cache_dir / (digest + suffix)
        if not target.exists():
            target.write_bytes(payload)
        elif hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError('corporate filing archive hash mismatch')
        return digest, target

    def collect(self) -> dict:
        started = self.clock()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        with self.database.connect() as connection:
            connection.executescript(SCHEMA)
            known = {row[0] for row in connection.execute('SELECT accession FROM corporate_filing_documents')}
        report = {'started_at': started.isoformat(), 'issuers': len(self.policy['issuers']),
                  'issuers_ok': 0, 'discovered': 0, 'captured': 0, 'already_captured': 0,
                  'deferred': 0, 'errors': [], 'research_only': True}
        pending = []
        for issuer in self.policy['issuers']:
            try:
                payload = self._request(f"https://data.sec.gov/submissions/CIK{normalize_cik(issuer['cik'])}.json", 'application/json')
                observed = self.clock()
                digest, _ = self._archive(payload, '.json')
                rows = parse_submissions(payload, issuer, observed, self.policy['lookback_days'])
                report['issuers_ok'] += 1
                report['discovered'] += len(rows)
                for row in rows:
                    if row['accession'] in known:
                        report['already_captured'] += 1
                    else:
                        pending.append({**row, 'metadata_hash': digest})
            except Exception as exc:
                report['errors'].append({'symbol': issuer['symbol'], 'stage': 'metadata', 'error': f'{type(exc).__name__}: {exc}'})
        pending.sort(key=lambda row: (row['filed_on'], row['accession']), reverse=True)
        selected = pending[:self.policy['max_documents_per_scan']]
        report['deferred'] = len(pending) - len(selected)
        for row in selected:
            try:
                payload = self._request(row['document_url'], 'text/html, text/plain')
                observed = self.clock()
                if not payload or len(payload) > self.policy['max_document_bytes']:
                    raise ValueError('filing document is empty or exceeds the byte limit')
                parser = FilingText(); parser.feed(payload.decode('utf-8', errors='replace')); parser.close()
                text = parser.text()
                if len(text) < 100 or not re.search(r'\b(?:8\s*-\s*K|current\s+report)\b', text, re.I):
                    raise ValueError('response is not a recognizable 8-K document')
                digest, path = self._archive(payload, '.document')
                with self.database.connect() as connection:
                    cursor = connection.execute('''INSERT OR IGNORE INTO corporate_filing_documents VALUES
                        (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
                        row['accession'], row['cik'], row['symbol'], row['form'], row['filed_on'],
                        row['accepted_at_reported'], row['metadata_observed_at'], observed.isoformat(),
                        row['document_url'], digest, row['metadata_hash'], str(path), json.dumps(row['items']),
                        json.dumps(row['features']), text[:self.policy['max_text_characters']],
                        int(len(text) > self.policy['max_text_characters']),
                    ))
                    report['captured'] += int(cursor.rowcount == 1)
            except Exception as exc:
                report['errors'].append({'symbol': row['symbol'], 'accession': row['accession'],
                                         'stage': 'document', 'error': f'{type(exc).__name__}: {exc}'})
        report['status'] = 'partial' if report['errors'] else ('backfill_pending' if report['deferred'] else 'ok')
        report['completed_at'] = self.clock().isoformat()
        with self.database.connect() as connection:
            connection.execute('INSERT INTO corporate_filing_runs(started_at,completed_at,status,report_json) VALUES (?,?,?,?)',
                               (report['started_at'], report['completed_at'], report['status'], json.dumps(report)))
        return report


def read_filing_research(database_path: Path) -> dict:
    """Read local data without creating a DB or requesting a filing."""
    if not Path(database_path).exists():
        return {'documents': [], 'latest_run': None}
    uri = Path(database_path).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute('BEGIN')
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='corporate_filing_documents'").fetchone():
            return {'documents': [], 'latest_run': None}
        rows = [dict(row) for row in connection.execute('SELECT * FROM corporate_filing_documents ORDER BY filed_on DESC,accession DESC LIMIT 200')]
        latest = connection.execute('SELECT report_json FROM corporate_filing_runs ORDER BY id DESC LIMIT 1').fetchone()
    for row in rows:
        row['items'] = json.loads(row.pop('items_json'))
        row['features'] = json.loads(row.pop('features_json'))
    return {'documents': rows, 'latest_run': json.loads(latest[0]) if latest else None}
