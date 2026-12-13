"""Normalize original SEC Form 4 purchase disclosures without using future prices."""
from __future__ import annotations

import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import io
import re
import json
from pathlib import Path
import urllib.parse
from zipfile import ZipFile

from .feeds import fetch_bytes, LinkCollector
from ..timeutils import utc_now

INDEX_URL = 'https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets'


def filing_date(value: str) -> date:
    value = value.strip()
    try:
        return date.fromisoformat(value)
    except ValueError:
        return datetime.strptime(value, '%d-%b-%Y').date()


def number(value: str) -> Decimal:
    try:
        result = Decimal(value.strip())
    except InvalidOperation as exc:
        raise ValueError('invalid disclosed number') from exc
    if not result.is_finite():
        raise ValueError('disclosed number must be finite')
    return result


def sample_accession(accession: str, seed: str, modulus: int, remainder: int) -> bool:
    if modulus < 1 or not 0 <= remainder < modulus:
        raise ValueError('invalid accession sampling policy')
    value = int.from_bytes(hashlib.sha256(f'{seed}:{accession}'.encode()).digest(), 'big')
    return value % modulus == remainder


def parse_quarter(path: Path, policy: dict) -> dict:
    """One signal per accession. Multiple owners/rows never multiply notional."""
    raw_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    counts = {}

    def reject(reason):
        counts[reason] = counts.get(reason, 0) + 1

    with ZipFile(path) as archive:
        names = {Path(name).name.upper(): name for name in archive.namelist()}

        def rows(name, required):
            if name not in names:
                raise ValueError(f'missing SEC table {name}')
            info = archive.getinfo(names[name])
            if info.file_size > 300_000_000:
                raise ValueError('SEC table exceeds supported size')
            with archive.open(names[name]) as source:
                reader = csv.DictReader(io.TextIOWrapper(source, encoding='utf-8-sig', newline=''), delimiter='\t')
                if not set(required) <= set(reader.fieldnames or []):
                    raise ValueError(f'{name}: required SEC fields missing')
                yield from reader

        submissions = {row['ACCESSION_NUMBER']: row for row in rows('SUBMISSION.TSV',
            ('ACCESSION_NUMBER','FILING_DATE','DOCUMENT_TYPE','ISSUERCIK','ISSUERTRADINGSYMBOL','AFF10B5ONE'))}
        owners = {}
        for row in rows('REPORTINGOWNER.TSV', ('ACCESSION_NUMBER','RPTOWNERCIK','RPTOWNER_RELATIONSHIP')):
            owners.setdefault(row['ACCESSION_NUMBER'], []).append(row)
        footnotes = {}
        for row in rows('FOOTNOTES.TSV', ('ACCESSION_NUMBER','FOOTNOTE_ID','FOOTNOTE_TXT')):
            footnotes.setdefault(row['ACCESSION_NUMBER'], []).append(row['FOOTNOTE_TXT'])
        purchases = {}
        for row in rows('NONDERIV_TRANS.TSV', ('ACCESSION_NUMBER','NONDERIV_TRANS_SK','SECURITY_TITLE',
            'TRANS_DATE','TRANS_FORM_TYPE','TRANS_CODE','TRANS_SHARES','TRANS_PRICEPERSHARE',
            'TRANS_ACQUIRED_DISP_CD','DIRECT_INDIRECT_OWNERSHIP','EQUITY_SWAP_INVOLVED')):
            reject('transaction_rows_seen')
            if row['TRANS_CODE'] != 'P' or row['TRANS_ACQUIRED_DISP_CD'] != 'A' or row['TRANS_FORM_TYPE'] != '4':
                reject('not_original_purchase_row'); continue
            if row['DIRECT_INDIRECT_OWNERSHIP'] != 'D' or row['EQUITY_SWAP_INVOLVED'] not in ('0','false','False'):
                reject('indirect_or_swap'); continue
            if not re.search(r'common\s+(?:stock|shares)|ordinary\s+shares', row['SECURITY_TITLE'], re.I):
                reject('unsupported_security_title'); continue
            try:
                shares, price = number(row['TRANS_SHARES']), number(row['TRANS_PRICEPERSHARE'])
                trans_day = filing_date(row['TRANS_DATE'])
                if shares <= 0 or price < Decimal(str(policy['minimum_filing_price_usd'])):
                    reject('invalid_or_low_price_purchase'); continue
            except (ValueError, KeyError):
                reject('invalid_purchase_row'); continue
            purchases.setdefault(row['ACCESSION_NUMBER'], []).append((row, shares*price, trans_day))
        signals = []
        for accession, items in purchases.items():
            sub = submissions.get(accession)
            if not sub or sub['DOCUMENT_TYPE'] != '4' or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession):
                reject('amendment_or_missing_submission'); continue
            if sub['AFF10B5ONE'].strip().lower() not in ('0','false'):
                reject('reported_or_unknown_trading_plan'); continue
            owner_rows = owners.get(accession, [])
            if not owner_rows or not any(re.search(r'OFFICER|DIRECTOR', owner['RPTOWNER_RELATIONSHIP'], re.I) for owner in owner_rows):
                reject('no_officer_or_director'); continue
            # Joint owner filings can include attributed or duplicated economic
            # interests. Avoid multiplying or guessing shared ownership here.
            if len({owner['RPTOWNERCIK'] for owner in owner_rows}) != 1:
                reject('joint_owner_filing'); continue
            text = ' '.join(footnotes.get(accession, []) + [sub.get('REMARKS','')])
            if re.search(r'private(?:ly)?\s+(?:placement|negotiated|transaction)|10b5[-–]?1|rule\s*10b5', text, re.I):
                reject('private_or_plan_footnote'); continue
            try:
                filed = filing_date(sub['FILING_DATE'])
                if any(not 0 <= (filed-item[2]).days <= policy['maximum_disclosure_delay_days'] for item in items):
                    reject('late_or_future_transaction_date'); continue
                symbol = sub['ISSUERTRADINGSYMBOL'].strip().upper()
                cik = str(int(sub['ISSUERCIK']))
            except (ValueError, TypeError):
                reject('invalid_submission'); continue
            if not re.fullmatch(r'[A-Z][A-Z0-9.]{0,9}', symbol):
                reject('unsupported_symbol'); continue
            keys = [row['NONDERIV_TRANS_SK'] for row, _, _ in items]
            if len(set(keys)) != len(keys):
                reject('duplicate_transaction_rows'); continue
            notional = sum((item[1] for item in items), Decimal('0'))
            if notional < Decimal(str(policy['minimum_disclosed_purchase_usd'])):
                reject('below_notional_threshold'); continue
            reject('eligible_before_sampling')
            if not sample_accession(accession, policy['sampling_seed'], policy['sample_hash_modulus'], policy['sample_hash_remainder']):
                reject('outside_predeclared_hash_sample'); continue
            signals.append({'accession': accession, 'symbol': symbol, 'issuer_cik': cik,
                'issuer_name': sub.get('ISSUERNAME',''), 'filing_date': filed.isoformat(),
                'latest_transaction_date': max(item[2] for item in items).isoformat(),
                'purchase_notional_usd': str(notional), 'owner_cik': owner_rows[0]['RPTOWNERCIK'],
                'owner_relationship': owner_rows[0]['RPTOWNER_RELATIONSHIP'],
                'transaction_ids': keys, 'plan_flag': 'reported_false',
                'footnotes': footnotes.get(accession, []),
                'source_url': f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace("-", "")}/{accession}-index.html',
                'availability_basis': 'end of filing day; precise acceptance timestamp absent',
                'source_archive_hash': raw_hash})
    return {'archive': path.name, 'archive_hash': raw_hash, 'coverage': counts,
            'signals': sorted(signals, key=lambda row: (row['filing_date'], row['accession']))}


class SecInsiderArchive:
    def __init__(self, user_agent: str, directory: Path):
        self.user_agent, self.directory = user_agent, directory
        self._urls = None

    def quarter_urls(self) -> dict:
        if self._urls is None:
            payload = fetch_bytes(INDEX_URL, self.user_agent, attempts=1, accept='text/html')
            collector = LinkCollector()
            collector.feed(payload.decode('utf-8'))
            urls = {}
            for href, _ in collector.links:
                url = urllib.parse.urljoin(INDEX_URL, href)
                parsed = urllib.parse.urlparse(url)
                match = re.search(r'/(20\d{2}q[1-4])_form345\.zip$', parsed.path, re.I)
                if match and parsed.scheme == 'https' and parsed.hostname == 'www.sec.gov':
                    urls[match[1].lower()] = url
            if not urls:
                raise ValueError('SEC dataset index contains no recognized archives')
            self._urls = urls
        return self._urls

    def fetch_quarter(self, quarter: str) -> Path:
        if not re.fullmatch(r'20\d{2}q[1-4]', quarter):
            raise ValueError('invalid SEC quarter')
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / f'{quarter}_form345.zip'
        source_path = target.with_suffix('.source.json')
        if source_path.exists():
            metadata = json.loads(source_path.read_text(encoding='utf-8'))
            if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != metadata['sha256']:
                raise ValueError('cached SEC archive hash mismatch')
            cached_url = urllib.parse.urlparse(metadata['url'])
            if cached_url.scheme != 'https' or cached_url.hostname != 'www.sec.gov' or not cached_url.path.endswith('/'+target.name):
                raise ValueError('cached SEC source metadata is invalid')
            if target.exists():
                return target
        url = self.quarter_urls().get(quarter)
        if url is None:
            raise ValueError(f'{quarter} is not published in the SEC archive index')
        if not target.exists():
            payload = fetch_bytes(url, self.user_agent, timeout=30, attempts=1, accept='application/zip')
            if len(payload) > 50_000_000:
                raise ValueError('SEC archive exceeds supported size')
            # Validate the completed ZIP before making it the reusable cache.
            with ZipFile(io.BytesIO(payload)) as archive:
                if not any(Path(name).name.upper() == 'SUBMISSION.TSV' for name in archive.namelist()):
                    raise ValueError('SEC archive lacks submission table')
            temporary = target.with_suffix('.zip.part')
            temporary.write_bytes(payload)
            temporary.replace(target)
        if not source_path.exists():
            source_path.write_text(json.dumps({'url':url,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
                                               'captured_at':utc_now().isoformat()},indent=2),encoding='utf-8')
        return target
