from unittest import TestCase
from finance_ai.official_statements import purchase_timing, parse_timestamp


class TimingTests(TestCase):
    def test_grouping_and_deadline(self):
        def at(hour):
            return parse_timestamp(f"2026-12-23T{hour:02}:00:00Z")
        rows = [dict(published=at(t).isoformat(), observed=at(10).isoformat()) for t in (2, 4)]
        events = dict(standby=[(at(7), at(9))], jumps=[(at(6), at(9))])
        data, batches = purchase_timing(rows, [at(10), at(3)], [(at(5), at(8))], events)
        self.assertEqual(len(batches), 1)
        self.assertEqual(batches[0]["Reports"], 2)
        self.assertEqual(batches[0]["Late"], 1)
        self.assertEqual(batches[0]["Searched before receipt"], 1)
        self.assertEqual(batches[0]["Late with cutoff in local gap"], 1)
        self.assertEqual(data[0]["local_overlap"], 240)
        self.assertTrue(data[0]["late"])
        self.assertFalse(data[1]["late"])

    def test_no_host_history(self):
        rows = [dict(published="2026-12-23T01:00:00Z", observed="2026-12-23T12:00:00Z"),
                dict(published=None, observed="2026-12-23T12:00:00Z")]
        data, batches = purchase_timing(rows, [], None, None)
        self.assertIsNone(data[0]["local_overlap"])
        self.assertEqual(batches[0]["Reports"], 1)
        self.assertIsNone(batches[0]["Late with cutoff in local gap"])
