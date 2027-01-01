from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.news_coverage import audit, coverage
from finance_ai.timeutils import parse_timestamp


class CoverageTests(TestCase):
    cutoff = parse_timestamp("2026-12-24T00:00:00Z")

    def test_boundary_duplicate_and_partial(self):
        polls = [(self.cutoff-timedelta(minutes=i),"ok","overlap") for i in range(0,1080,5)]
        result = coverage(polls*2,self.cutoff)
        self.assertTrue(result["continuous"])
        self.assertEqual(result["polls"],216)
        self.assertFalse(coverage(polls[2:],self.cutoff)["continuous"])
        self.assertFalse(coverage(polls[:-1],self.cutoff)["continuous"])
        result = coverage(polls+[(self.cutoff,"ok","age_limit")],self.cutoff)
        self.assertEqual(result["limited"],1)
        self.assertFalse(result["continuous"])

    def test_incomplete_and_unrelated_logs_do_not_count(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"logs").mkdir()
            text = '{"tagged_news":{"observed":"2026-12-23T23:00:00Z","status":"ok","coverage":"end"}}'
            (root/"logs/serve-x.err.log").write_text(text)
            (root/"logs/serve-x.log").write_text('broken\n{}\n'+text+'\n{"tagged_news":')
            (root/"logs/worker-abc123.log").write_text(text.replace("23:00:00","23:30:00"))
            (root/"logs/worker-abc123.err.log").write_text(text.replace("23:00:00","23:45:00"))
            result = audit(root,[self.cutoff])[self.cutoff]
            self.assertEqual(result["polls"],2)
            self.assertEqual(result["longest_minutes"],1020.)
            self.assertEqual(coverage([],self.cutoff)["longest_minutes"],1080.)

    def test_unobserved_days_are_not_negative_evidence(self):
        from finance_ai.news_coverage import study_label
        empty = coverage([], self.cutoff)
        self.assertEqual(study_label("no_match", empty), "Coverage incomplete")
        self.assertEqual(study_label("scored", empty), "Scored")
        self.assertEqual(study_label("missed", empty), "Missed")
        self.assertEqual(study_label("no_match", dict(continuous=True)), "No match")


class SignalTimingTests(TestCase):
    def test_first_poll_requires_receipt_confirmation(self):
        from finance_ai.news_coverage import signal_timing
        end = parse_timestamp("2026-12-24T00:00:00Z")
        start = end - timedelta(hours=8)
        records = {"DIS": [1, 2, start.isoformat(), end.isoformat(), "a"]}
        polls = [(start, "ok", "end"), (start+timedelta(hours=1), "partial", "page_limit")]
        def row():
            return signal_timing(records, polls)[0]
        self.assertEqual(row()["First verified poll"], "Unknown")
        polls.append((end, "ok", "overlap"))
        self.assertEqual(row()["First verified poll"], "Yes")
        polls.extend([(end-timedelta(minutes=1), "ok", "end")]*2)
        self.assertEqual(row()["First verified poll"], "No")
        self.assertEqual(row()["Earlier verified polls"], 1)
