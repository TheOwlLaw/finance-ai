from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.forecast_watch import refresh
from analysis.truce_forecast import score
from analysis.leader_lag_forward import score as lag_score
from finance_ai.forecast_outcomes import validate, outcome
from finance_ai.timeutils import parse_timestamp


class ForecastTests(TestCase):
    def setUp(self):
        self.now = parse_timestamp("2026-12-24T18:20:00Z")
        raw = {s: [dict(t="2026-12-24T05:00:00Z", o=100, c=c)] for s,c in [('FXI',102),('SPY',101)]}
        self.result = dict(raw=raw, checked=self.now.isoformat(), status="scored", **score(raw))

    def test_due_and_idempotent(self):
        with TemporaryDirectory() as folder, patch("analysis.forecast_watch.utc_now", return_value=self.now):
            root = Path(folder)
            check = Mock(return_value=self.result)
            self.assertEqual(refresh(root,"fxi",self.now-timedelta(minutes=5),check),"pending")
            check.assert_not_called()
            for _ in range(2):
                self.assertEqual(refresh(root,"fxi",self.now,check),"scored")
            check.assert_called_once()
            self.assertAlmostEqual(outcome(root,"fxi",self.now)[0],.9)

    def test_conflicting_results(self):
        for change in (dict(beat=False), dict(net_excess_pp=999), dict(checked="2026-12-24T18:10:00Z"),
                       dict(checked="2026-12-24T18:21:00Z")):
            with self.assertRaises(ValueError):
                validate("fxi",dict(self.result,key="fxi",**change),self.now)

    def test_lag_window(self):
        days = [date(2026,12,24)+timedelta(days=i) for i in range(34)]
        dates = [str(d) for d in days if d.weekday()<5 and str(d) not in
                 ("2026-12-25","2027-01-01","2027-01-18")]
        raw = {s:[dict(t=d+"T05:00:00Z",o=100,h=102,l=99,c=c) for d in dates]
               for s,c in [('DBC',101),('SPY',102)]}
        record = dict(key="lag",raw=raw,sessions=dates,status="scored",
                      checked="2027-01-26T21:17:00Z",**lag_score(raw,dates))
        gap, hit = validate("lag",record,parse_timestamp(record["checked"]))
        self.assertTrue(hit)
        self.assertAlmostEqual(gap,.999/1.001)
        raw["DBC"].pop()
        with self.assertRaises(ValueError):
            lag_score(raw,dates)

    def test_interrupted_write_can_retry(self):
        from finance_ai.forecast_outcomes import archive

        def interrupted(path, record):
            path.write_text('{"payload":')
            raise OSError("Interrupted")

        with TemporaryDirectory() as folder, patch("analysis.forecast_watch.utc_now", return_value=self.now):
            root = Path(folder)
            with patch("analysis.forecast_watch.store", side_effect=interrupted), self.assertRaises(OSError):
                refresh(root, "fxi", self.now, lambda: self.result)
            self.assertFalse(archive(root, "fxi").exists())
            self.assertEqual(refresh(root, "fxi", self.now, lambda: self.result), "scored")

    def test_racing_writers_keep_first_score(self):
        from analysis.forecast_watch import publish
        from finance_ai.forecast_outcomes import archive
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = archive(root, "fxi")
            publish(path, dict(self.result, key="fxi"))
            original = path.read_bytes()
            publish(path, dict(self.result, key="fxi", beat=False))
            self.assertEqual(path.read_bytes(), original)
            self.assertTrue(outcome(root,"fxi",self.now)[1])

    def test_substituted_session_is_rejected_before_pricing(self):
        from finance_ai.strategy_experiment import digest
        from analysis.leader_lag_forward import CALENDAR
        days = [date(2026,12,24)+timedelta(days=i) for i in range(34)]
        dates = [str(d) for d in days if d.weekday()<5 and str(d) not in
                 ("2026-12-25","2027-01-01","2027-01-18")]
        self.assertEqual(digest(dates), CALENDAR)
        dates[1] = "2026-12-25"
        with self.assertRaisesRegex(ValueError, "Unexpected holding window"):
            lag_score({}, dates)
