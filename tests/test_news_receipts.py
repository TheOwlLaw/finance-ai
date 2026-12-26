from unittest import TestCase
import sqlite3

from analysis.news_receipts import compare
from finance_ai.news_only import initialize


class ReceiptTests(TestCase):
    def setUp(self):
        self.news = sqlite3.connect(":memory:")
        self.main = sqlite3.connect(":memory:")
        for db in (self.main, self.news):
            self.addCleanup(db.close)
        initialize(self.news)
        self.news.executescript("""
            INSERT INTO polls VALUES(1,'endorsement',NULL,'2026-12-23T05:00:00Z','ok',0,0);
            INSERT INTO polls VALUES(2,'endorsement',NULL,'2026-12-23T12:00:00Z','ok',1,1);
            INSERT INTO headlines VALUES('endorsement','https://example.org','Trump backs NVIDIA',
                '2026-12-23T12:00:00Z','2026-12-23T06:00:00Z','rss_date',2);
        """)
        self.main.executescript("""
            CREATE TABLE events(id,canonical_url,provider);
            CREATE TABLE event_versions(id,event_id,title,published_at,retrieved_at,authority,version,
                source_metadata_json DEFAULT '{"transport":"google_news_rss_fallback"}');
            INSERT INTO events VALUES(1,'https://example.org','Market-Moving Statements');
            INSERT INTO event_versions(id,event_id,title,published_at,retrieved_at,authority,version) VALUES(1,1,'Trump backs NVIDIA','2026-12-23T06:00:00.000000+00:00',
                '2026-12-23T12:05:00Z','secondary_news',1);
        """)

    def test_deadline_and_lead(self):
        result = compare(self.news, self.main)
        self.assertEqual(result['median_lead_minutes'], 5)
        self.assertEqual(result['counts']['collector_only_timely'], 1)
        self.news.execute("UPDATE headlines SET poll_id=1")
        self.assertIsNone(compare(self.news, self.main)['median_lead_minutes'])

    def test_exclude_revisions_and_unmatched(self):
        for change, result in [("time_basis='gdelt_seen'", "unverified_time"),
                               ("time_basis='rss_date', source_time='2026-12-23T06:01:00Z'", "changed_date"),
                               ("title='New wording'", "changed_title"),
                               ("url='https://different.org'", "unmatched")]:
            self.news.execute("UPDATE headlines SET " + change)
            self.assertEqual(compare(self.news, self.main)['counts'], {result: 1})

    def test_bidirectional_coverage(self):
        def coverage():
            return compare(self.news, self.main)['coverage']['endorsement']

        self.assertEqual(coverage()['shared'], 1)
        self.news.execute("UPDATE headlines SET url='https://other.org'")
        self.assertEqual(coverage(), dict(shared=0, main_only_so_far=1,
                                         collector_only_so_far=1, conflicting=0))
        self.main.execute("UPDATE event_versions SET source_metadata_json='{}'")
        self.assertEqual(coverage()['main_only_so_far'], 0)
        self.news.execute("UPDATE headlines SET source_time='2026-12-23T05:00:00Z'")
        self.assertFalse(any(coverage().values()))

    def test_conflict_is_not_a_speed_win(self):
        self.main.execute("UPDATE event_versions SET title='Different title'")
        result = compare(self.news, self.main)
        self.assertEqual(result['coverage']['endorsement']['conflicting'], 1)
        self.assertIsNone(result['median_lead_minutes'])

    def test_collector_gap_resets_speed_sample(self):
        result = compare(self.news, self.main)
        self.assertEqual(result['continuous_collector_samples'], 0)
        self.assertIsNone(result['continuous_collector_median_minutes'])
        self.news.execute("UPDATE polls SET completed='2026-12-23T11:55:00Z' WHERE id=1")
        self.news.execute("UPDATE headlines SET source_time='2026-12-23T11:56:00Z'")
        self.main.execute("UPDATE event_versions SET published_at='2026-12-23T11:56:00Z'")
        result = compare(self.news, self.main)
        self.assertEqual(result['continuous_collector_samples'], 1)
        self.assertEqual(result['continuous_collector_median_minutes'], 5)
