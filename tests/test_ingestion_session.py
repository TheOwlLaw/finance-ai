from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from finance_ai.storage import Database


class IngestionSessionTests(TestCase):
    def test_commit_rollback_nested_and_thread_isolation(self):
        with TemporaryDirectory() as tmp:
            db = Database(Path(tmp)/'check.db')
            def count():
                with db.connect() as other:
                    return other.execute('SELECT count(*) FROM staging').fetchone()[0]
            with db.ingestion_session():
                with db.connect() as first:
                    first.execute('CREATE TABLE staging(id INTEGER PRIMARY KEY)')
                    first.execute('INSERT INTO staging VALUES (1)')
                    self.assertEqual(count(),0)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    self.assertEqual(pool.submit(count).result(),1)
                with self.assertRaises(sqlite3.IntegrityError):
                    with db.connect() as reused:
                        self.assertIs(reused,first)
                        reused.execute('INSERT INTO staging VALUES (2)')
                        reused.execute('INSERT INTO staging VALUES (1)')
                self.assertEqual(count(),1)
            with self.assertRaises(sqlite3.ProgrammingError):
                first.execute('SELECT 1')
            self.assertEqual(count(),1)
