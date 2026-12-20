import json
import unittest
from analysis.trial_latency import describe, measure


def stage(label, seconds):
    return json.dumps(dict(runtime_stage=label, observed_at=f"2026-12-20T01:00:{seconds:02}+00:00"))


class LatencyTests(unittest.TestCase):
    def test_restarts_and_truncation(self):
        rows, checks, lost, pending = measure([
            stage("ingestion", 1), stage("ingestion", 5), "partial",
            stage("supervision", 9), stage("prospective_trial", 12),
            stage("cycle_complete", 14), stage("ingestion", 21)])
        self.assertEqual(rows, [{"ingestion": 4, "supervision": 3}])
        self.assertEqual((len(checks), lost, pending), (1, 1, True))

    def test_no_trial_or_clock_reversal(self):
        self.assertEqual(measure([stage("ingestion", 8), stage("cycle_complete", 9),
                                  stage("ingestion", 11), stage("prospective_trial", 10)]),
                         ([], [], 2, False))
        self.assertEqual(describe(range(1,21)), [10.5, 19, 20])
        self.assertIsNone(describe([]))

    def test_completed_provider_intervals(self):
        from analysis.trial_latency import providers, sqlite3, datetime, closing
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE ingestion_runs(provider, started_at, completed_at)")
            start = datetime.fromisoformat("2026-12-20T00:00:00+00:00")
            db.executemany("INSERT INTO ingestion_runs VALUES(?,?,?)", [
                ("pending", start.isoformat(), None),
                ("old", "2026-12-19T23:59:58+00:00", start.isoformat()),
                ("feed", start.isoformat(), "2026-12-20T00:00:03+00:00")])
            self.assertEqual(providers(db, start), [("feed", [3.0])])
