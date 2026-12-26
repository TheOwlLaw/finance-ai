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
        connection.execute('BEGIN')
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


def prepare_copy(database: Path, output: Path, old_root: str, local_archive: Path, target_root: str) -> dict:
    """Rewrite only a newly created review copy, after validating that snapshot."""
    database = database.resolve(strict=True)
    output = output.absolute()
    # Exclusive creation refuses existing files and symlinks, including the source.
    with output.open('xb'):
        pass
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(output)) as destination:
            source.backup(destination)
    report = audit(output, old_root, local_archive, target_root)
    with closing(sqlite3.connect(output)) as destination:
        with destination:
            for mapping in report['mappings']:
                table = mapping['table']
                if table not in TABLES:
                    raise ValueError('Unknown evidence table')
                cursor = destination.execute(f'''UPDATE {table} SET raw_path=?
                    WHERE accession=? AND document_url=? AND raw_path=? AND content_hash=?''',
                    (mapping['target_path'], mapping['accession'], mapping['document_url'],
                     mapping['old_path'], mapping['sha256']))
                if cursor.rowcount != 1:
                    raise ValueError('Evidence identity changed during copy migration')
            if destination.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('Migrated copy failed integrity check')
    report.update(mode='local_review_copy', output=str(output),
                  output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  limitations='Only corporate archive paths changed in a separate copy. No upload, execution or host handoff occurred; this is not a deployable final snapshot while the source worker remains active.')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path)
    parser.add_argument('--old-root', required=True)
    parser.add_argument('--local-archive', required=True, type=Path)
    parser.add_argument('--target-root', default='/srv/finance-ai/data/corporate_filings')
    parser.add_argument('--review-copy', type=Path, help='Create a new local ledger copy; refuses overwrite')
    args = parser.parse_args()
    if args.review_copy:
        result = prepare_copy(args.database, args.review_copy, args.old_root, args.local_archive, args.target_root)
    else:
        result = audit(args.database, args.old_root, args.local_archive, args.target_root)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
