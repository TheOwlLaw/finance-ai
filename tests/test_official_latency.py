from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from finance_ai.official_latency import audit
from finance_ai.official_watch import record


class LatencyTests(unittest.TestCase):
    def test_first_observation_and_gaps(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'news.db'
            with closing(sqlite3.connect(path)) as db:
                for clock, urls in [('06:00','a'), ('06:15','ab'), ('08:00','abcd')]:
                    rows = [dict(url=u, published='Thu, 17 Dec 2026 00:00:00 GMT' if u != 'd' else None)
                            for u in urls]
                    record(db, dict(observed=f'2026-12-17T{clock}:00+00:00', review=rows, scanned=len(rows)))
            report = audit(path)
            self.assertEqual(report['first_seen'], dict(initial=1, continuous=1, after_gap=1, invalid=1))
            self.assertEqual(report['within_six_hours'], 1)
            self.assertEqual(report['longest_gap_minutes'], 105)
