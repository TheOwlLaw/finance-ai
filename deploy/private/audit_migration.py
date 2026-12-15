"""Read-only evidence audit for a proposed Windows-to-Linux ledger handoff."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path, PureWindowsPath, PurePosixPath
import sqlite3


TABLES = ('corporate_filing_documents', 'corporate_filing_exhibits')


def audit(database: Path, old_root: str, local_archive: Path, target_root: str) -> dict:
    """Verify archives and propose mappings; never alter the ledger or files."""
    old = PureWindowsPath(old_root)
    target = PurePosixPath(target_root)
    if not old.is_absolute() or not target.is_absolute() or '..' in target.parts:
        raise ValueError('Absolute, normalized source and destination roots required')
    archive = local_archive.resolve(strict=True)
    rows = []
    with closing(sqlite3.connect(database.resolve(strict=True).as_uri() + '?mode=ro', uri=True)) as connection:
        integrity = connection.execute('PRAGMA integrity_check').fetchall()
        if integrity != [('ok',)]:
            raise ValueError('Ledger integrity check failed')
        for table in TABLES:
            for accession, url, path, sha in connection.execute(
                    f'SELECT accession,document_url,raw_path,content_hash FROM {table}'):
                relative = PureWindowsPath(path).relative_to(old)
                if not relative.parts or any(part in ('..', '.') or ':' in part for part in relative.parts):
                    raise ValueError('Unsafe evidence path')
                local = archive.joinpath(*relative.parts).resolve(strict=True)
                if not local.is_relative_to(archive) or not local.is_file():
                    raise ValueError('Evidence path escapes archive')
                actual = hashlib.sha256(local.read_bytes()).hexdigest()
                if actual != sha:
                    raise ValueError('Evidence hash mismatch')
                rows.append({'table': table, 'accession': accession, 'document_url': url,
                             'old_path': path, 'target_path': str(target.joinpath(*relative.parts)),
                             'sha256': actual})
    return {'mode': 'read_only_proposal', 'integrity': 'ok', 'verified_references': len(rows),
            'mappings': rows, 'limitations': 'Corporate filing archives only; no state has been transferred or rewritten.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path)
    parser.add_argument('--old-root', required=True)
    parser.add_argument('--local-archive', required=True, type=Path)
    parser.add_argument('--target-root', default='/srv/finance-ai/data/corporate_filings')
    args = parser.parse_args()
    print(json.dumps(audit(args.database, args.old_root, args.local_archive, args.target_root), indent=2))


if __name__ == '__main__':
    main()
