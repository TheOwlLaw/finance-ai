from unittest import TestCase
from analysis.dbc_range import fit, metrics, samples, scale


class RangeTests(TestCase):
    def test_only_prior_closes_determine_scale(self):
        days = list(range(43))
        bars = {s:{d:dict(o=100,c=100+(d%2 if s=="DBC" else 0)) for d in days}
                for s in ("DBC","SPY")}
        (vol,gap), = samples(days,bars)
        self.assertEqual(gap,0)
        bars["DBC"][22]["c"] = 175
        bars["DBC"][42]["c"] = 110
        (updated,actual), = samples(days,bars)
        self.assertEqual(vol,updated)
        self.assertAlmostEqual(actual,10*.999/1.001)
        with self.assertRaises(ValueError):
            scale(days[:21],bars)

    def test_empirical_quantile_and_score(self):
        self.assertEqual(fit([(2,i) for i in range(1,6)]),(4,2))
        self.assertEqual(metrics([(1,2),(1,3)],lambda x:2),(.5,4,9))

class ForwardRange(TestCase):
    def test_different_hits_and_missing_bar(self):
        from finance_ai.dbc_range_report import DATES, score
        raw = {s:[dict(t=d+"T05:00:00Z",o=100,c=100,l=99,h=110) for d in DATES]
               for s in ("DBC","SPY")}
        raw["DBC"][-1]["c"] = 106.8
        result = score(raw)
        self.assertAlmostEqual(result["scores"]["Fixed"],13.9262)
        self.assertGreater(result["scores"]["Recent volatility"],13.9262)
        raw["DBC"].pop(2)
        with self.assertRaises(ValueError):
            score(raw)

    def test_capture_once_and_replay(self):
        from finance_ai import dbc_range_report as report
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch, Mock
        from datetime import timedelta
        with TemporaryDirectory() as folder, patch.object(report,"utc_now") as clock, patch(
                "finance_ai.form4_forward.clients") as clients:
            root = Path(folder)
            clock.return_value = report.DUE-timedelta(seconds=1)
            self.assertEqual(report.refresh(root),"pending")
            clients.assert_not_called()
            broker,market = Mock(),Mock()
            clients.return_value = broker,market
            market.feed = "sip"
            market.daily_bars_batch.return_value = {
                s:[dict(t=d+"T05:00:00Z",o=100,c=100,l=99,h=110) for d in report.DATES]
                for s in ("DBC","SPY")}
            broker.calendar.return_value = [dict(date=d,close="16:00") for d in report.DATES]
            broker.clock.return_value = dict(timestamp=report.DUE.isoformat())
            clock.return_value = report.DUE
            self.assertEqual(report.refresh(root),"scored")
            self.assertEqual(report.refresh(root),"scored")
            clients.assert_called_once()
            with self.assertRaises(ValueError):
                report.read(root,report.DUE-timedelta(seconds=1))


class ConditionalRange(TestCase):
    def test_overlap_and_inclusive_boundaries(self):
        from analysis.dbc_range_selection import coverage
        rows = [dict(entry=i,end=i+20,vol=1,gap=g)
                for i,g in [(0,-2),(1,1),(22,-1),(43,2)]]
        self.assertEqual(coverage(rows,lambda x:x),
                         dict(total=4,below=1,above=1,inside=2,disjoint=3,inside_range=(1,2)))


class DirectionTests(TestCase):
    def test_pending_score_ties_and_cost_basis(self):
        from finance_ai.dbc_range_report import forecast_rows
        self.assertTrue(all("Direction" not in r for r in forecast_rows()))
        self.assertEqual(forecast_rows(0)[0]["Direction"],"Tie")
        rows = forecast_rows(-1)
        self.assertEqual(rows[0]["Direction"],"Incorrect")
        self.assertEqual(rows[1]["Direction"],"Correct")
        self.assertEqual(rows[2]["Absolute error"],"0.215 pp")
        self.assertEqual(rows[3]["Absolute error"],"0.387 pp")
        self.assertEqual(rows[4]["Absolute error"],"1.000 pp")
        self.assertEqual(forecast_rows(1)[0]["Direction"],"Correct")
        with self.assertRaises(ValueError):
            forecast_rows(float("nan"))

    def test_incremental_error_independent_of_direction(self):
        from finance_ai.dbc_range_report import ridge_review
        self.assertIn("0.699 pp",ridge_review())
        self.assertIn("reduced",ridge_review(-.70))
        self.assertIn("increased",ridge_review(-.69))
        self.assertIn("increased",ridge_review(1))
        self.assertIn("less than",ridge_review(-.6988))
        with self.assertRaises(ValueError):
            ridge_review(float("inf"))
