from unittest import TestCase
from analysis.spy_early_risk import stamp, MIN, feature, evaluate, forecast


class EarlyRisk(TestCase):
    def test_no_later_print(self):
        a,b = dict(date="2026-12-28",close="16:00"),dict(date="2026-12-29",open="09:30")
        t = stamp(b,"open")
        spy = {stamp(a,"close")-MIN:dict(c=100),t-200*MIN:dict(c=110)}
        self.assertIsNone(feature(spy,a,b))
        spy[t-210*MIN] = dict(c=99.5)
        self.assertTrue(feature(spy,a,b))
        spy[t-201*MIN] = dict(c=100)
        self.assertFalse(feature(spy,a,b))

    def test_unseen_group_defaults_to_baseline(self):
        self.assertEqual(forecast([("a",False,True)],True),(2/3,2/3))

    def test_block_is_frozen(self):
        past = [(str(i),True,True) for i in range(50)]
        scores = list(evaluate([("past",past),("later",[("b",False,False),("c",False,True)])]))
        self.assertEqual(scores,[("later",2,0)])
        with self.assertRaises(ValueError):
            list(evaluate([("past",past),("repeat",past)]))

    def test_bad_prices_do_not_prevent_retry(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import Mock,patch
        from analysis.spy_early_risk import report
        from analysis.forecast_watch import publish
        from finance_ai.timeutils import parse_timestamp
        day = "2026-12-29T"
        now = parse_timestamp(day+"21:07Z")
        market = Mock(feed="sip")
        bars = {s:[dict(t=day+"14:35Z",o=100),dict(t=day+"20:50Z",o=p)]
                for s,p in [("DBC",99),("SPY",100)]}
        market.adjusted_minutes_batch.side_effect = [{**bars,"DBC":[]},bars]
        with TemporaryDirectory() as folder, patch("hashlib.sha256") as digest:
            digest.return_value.hexdigest.return_value = "35088474ab484057058fa53757b51ff8d37eaddacea7543352250be78108374a"
            root = Path(folder)
            path = root/"research_runs/spy-early-risk-v1/call.json"
            publish(path,dict(at=day+"11:35Z",history=[],flag=False,p=.5,baseline=.5))
            self.assertEqual(report(root,now-MIN,market)["status"],"pending")
            with self.assertRaises(KeyError):
                report(root,now,market)
            self.assertEqual(report(root,now)["status"],"awaiting quotes")
            result = report(root,now,market)
            self.assertTrue(result["event"])
            self.assertAlmostEqual(result["gap"],-1)
            self.assertEqual(result["model_error"],.25)
            self.assertEqual(result,report(root,now))
            self.assertEqual(market.adjusted_minutes_batch.call_count,2)
