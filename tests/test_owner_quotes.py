import unittest
from analysis.owner_quotes import report, NAMES


class QuoteTests(unittest.TestCase):
    def test_spy_diagnostic_keeps_failed_sector_control(self):
        from analysis.filing_spy import compare
        first = dict(self.q, JETS={"error": "unavailable"})
        self.assertNotIn("excess_bp", compare(first)["DAL"])
        row = compare(first, self.q)["DAL"]
        self.assertEqual(row["full_failures"], [("entry", "JETS", None)])
        self.assertEqual(row["excess_bp"], 0)
        for symbol in ("DAL", "SPY"):
            bad = dict(self.q, **{symbol: {"error": "unavailable"}})
            self.assertNotIn("excess_bp", compare(first, bad)["DAL"])
            self.assertNotIn("excess_bp", compare(bad, self.q)["DAL"])

    def setUp(self):
        self.q = {s: dict(time="2026-12-18T14:34:59Z", bid=100, ask=100.01)
                  for s in NAMES + ["SPY"]}

    def test_cross_and_equal_dollars(self):
        end = dict(self.q, CLNE=dict(self.q["CLNE"], bid=102, ask=102.01))
        self.assertEqual(report(self.q, end)["IWM"]["excess_bp"]["SPY"], 99.99)
        self.assertNotIn("excess_bp", report(self.q)["JETS"])

    def test_missing_preserves_other_group(self):
        start = dict(self.q, FMAO={"error": "unavailable"})
        rows = report(start, self.q)
        self.assertNotIn("excess_bp", rows["IWM"])
        self.assertFalse(rows["JETS"]["diagnostic_only"])

    def test_cost_and_skew(self):
        start = dict(self.q, DAL=dict(self.q["DAL"], ask=101),
                     IWM=dict(self.q["IWM"], time="2026-12-18T14:34:50Z"))
        rows = report(start, self.q)
        self.assertTrue(rows["IWM"]["diagnostic_only"])
        self.assertTrue(rows["JETS"]["diagnostic_only"])
        self.assertLess(rows["JETS"]["excess_bp"]["SPY"], -90)

    def test_recovery_and_repeat(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from analysis import owner_quotes as study
        broker = Mock()
        broker.calendar.return_value = study.load(study.Path("analysis/dal_owner_registration.json"))["calendar"]
        with TemporaryDirectory() as folder, patch.object(study, "OUT", study.Path(folder)), \
                patch.object(study, "clients", return_value=(broker, Mock())), \
                patch.object(study, "utc_now") as now, patch.object(study, "latest") as latest:
            latest.return_value = {s: {"bp": 100, "ap": 100.01, "bs": 1, "as": 1,
                                       "t": self.q[s]["time"]} for s in self.q}
            now.return_value = study.datetime.fromisoformat("2026-12-21T09:50:00-05:00")
            self.assertEqual(study.refresh()["status"], "waiting")
            latest.assert_not_called()
            now.return_value = study.datetime.fromisoformat("2026-12-29T09:50:00-05:00")
            self.assertEqual(study.refresh()["status"], "complete")
            self.assertEqual(study.refresh()["status"], "complete")
            self.assertEqual(latest.call_count, 2)
            self.assertTrue((study.OUT / "complete.json").exists())

    def test_earnings_checks_every_benchmark(self):
        end = dict(self.q, DRI=dict(self.q["DRI"], bid=101, ask=101.01))
        self.assertEqual(set(report(self.q, end)["XLY"]["excess_bp"]), {"SPY","XLY","WGO"})
        result = report(dict(self.q, WGO={"error":"unavailable"}),end)
        self.assertNotIn("excess_bp", result["XLY"])
        self.assertIn("excess_bp", result["JETS"])
