import hashlib
import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('migration_audit', Path(__file__).resolve().parents[1] / 'deploy/private/audit_migration.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MigrationAuditTests(unittest.TestCase):
    def test_hash_validation_and_no_database_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'archive'
            archive.mkdir()
            body = archive / 'body.html'
            body.write_bytes(b'captured evidence')
            database = root / 'copy.sqlite3'
            sha = hashlib.sha256(body.read_bytes()).hexdigest()
            with sqlite3.connect(database) as connection:
                for table in MODULE.TABLES:
                    connection.execute(f'CREATE TABLE {table} (accession,document_url,raw_path,content_hash)')
                    connection.execute(f'INSERT INTO {table} VALUES (?,?,?,?)', ('a','https://example.test',r'C:\old\archive\body.html',sha))
            connection.close()
            before = database.read_bytes()
            result = MODULE.audit(database, r'C:\old\archive', archive, '/srv/evidence')
            self.assertEqual(result['verified_references'], 2)
            self.assertEqual(result['mappings'][0]['target_path'], '/srv/evidence/body.html')
            self.assertEqual(database.read_bytes(), before)
            output=root/'linux-review.sqlite3'
            migrated=MODULE.prepare_copy(database,output,r'C:\old\archive',archive,'/srv/evidence')
            self.assertEqual(migrated['mode'],'local_review_copy')
            self.assertEqual(database.read_bytes(),before)
            with sqlite3.connect(output) as check:
                self.assertEqual(check.execute('SELECT raw_path FROM corporate_filing_documents').fetchone()[0],'/srv/evidence/body.html')
            check.close()
            with self.assertRaises(FileExistsError):
                MODULE.prepare_copy(database,output,r'C:\old\archive',archive,'/srv/evidence')
            body.write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                MODULE.audit(database, r'C:\old\archive', archive, '/srv/evidence')
            with self.assertRaises(ValueError):
                MODULE.audit(database, r'C:\different', archive, '/srv/evidence')


if __name__ == '__main__':
    unittest.main()
