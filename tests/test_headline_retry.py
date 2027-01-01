from datetime import timedelta
import sqlite3
from unittest import TestCase
from unittest.mock import patch
from finance_ai.headline_study import initialize, price_next, parse_timestamp


class RetryTests(TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        initialize(self.db)
        self.now = parse_timestamp("2026-12-29T04:00:00Z")
        self.add("old",80)

    def add(self,article,attempts):
        self.db.execute("""INSERT INTO headline_calls(policy,article,session,closing,attempts)
            VALUES ('p',?,'2026-12-24','2026-12-24T18:00:00Z',?)""",(article,attempts))

    def price(self,minutes=0):
        return price_next(self.db,["p"],None,self.now+timedelta(minutes=minutes))

    @patch("finance_ai.headline_study.measure",side_effect=[ValueError(),(.02,"proof"),(.01,"late")])
    def test_failure_waits_and_recovers_without_blocking(self,measure):
        self.assertEqual(parse_timestamp(self.price()["retry_at"]),self.now+timedelta(hours=6))
        self.add("fresh",0)
        self.price(1)
        self.price(359)
        self.assertEqual(measure.call_count,2)
        self.assertEqual(measure.call_args.args[0]["article"],"fresh")
        self.price(360)
        self.assertEqual(self.db.execute("SELECT count(*) FROM headline_retry").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT count(excess) FROM headline_calls").fetchone()[0],2)

    @patch("finance_ai.headline_study.measure",side_effect=ValueError())
    def test_initial_retry(self,measure):
        self.add("fresh",0)
        self.assertEqual(parse_timestamp(self.price()["retry_at"]),self.now)
