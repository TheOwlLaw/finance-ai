from unittest import TestCase
from analysis.chip_overnight import replay


class OvernightTests(TestCase):
    def setUp(self):
        self.dates = ["2027-01-04","2027-01-05","2027-01-06"]
        self.raw = {s:[dict(t=d+"T14:30Z",o=p,c=p) for d,p in zip(self.dates,seq)]
                    for s,seq in (("SOXX",[100,95,110]),("SPY",[100,102,104]))}

    def test_hold_switch_and_missing(self):
        choices = [["SOXX","SOXX"],None,["SPY","SOXX"]]
        a,b,c = replay(self.dates,choices,self.raw)
        fee = 9990/10010
        self.assertEqual([r["Fills incl. exit"] for r in (a,b,c)],[4,2,2])
        self.assertAlmostEqual(a["Return (%)"],100*(1.1*fee**2-1))
        self.assertAlmostEqual(b["Return (%)"],100*(1.1*fee-1))
        self.assertAlmostEqual(c["Return (%)"],100*(1.04*fee-1))

    def test_one_decision_replay_carries_and_reprices_switches(self):
        from analysis.chip_overnight import sensitivity
        picks = [["SPY","SOXX"],None,["SOXX","SOXX"]]
        result = sensitivity(self.dates,picks,self.raw)
        self.assertEqual(picks[0][0],"SPY")
        self.assertEqual(len(result["cases"]),1)
        case = result["cases"][0]
        self.assertEqual(case["Replaced pick"],self.dates[0])
        self.assertAlmostEqual(case["vs trend (pp)"],0)
        self.assertAlmostEqual(case["vs SPY (pp)"],6*9990/10010)
        self.assertAlmostEqual(result["gross"],-6)
        self.assertLess(result["cost_effect"],0)
        self.assertAlmostEqual(result["net"],result["gross"]+result["cost_effect"])

    def test_changes_are_removed_individually(self):
        from analysis.chip_overnight import sensitivity
        picks = [["SPY","SOXX"]]*3
        cases = sensitivity(self.dates,picks,self.raw)["cases"]
        self.assertEqual(len(cases),3)
        self.assertAlmostEqual(cases[1]["vs SPY (pp)"],
                               100*(1.02*110/95*(9990/10010)**3-1.04*9990/10010))

    def test_all_missing_stays_in_cash(self):
        a,b,c = replay(self.dates,[None]*3,self.raw)
        self.assertEqual(a["Fills incl. exit"],0)
        self.assertEqual(b["Return (%)"],0)
        self.assertLess(a["vs hold SPY (pp)"],0)
        self.raw["SPY"].pop()
        with self.assertRaises(ValueError):
            replay(self.dates,[None]*3,self.raw)

    def test_archive_is_read_only_and_bound_to_prior_calls(self):
        from analysis import chip_overnight as o
        from tempfile import TemporaryDirectory
        from unittest.mock import patch,Mock
        calendar = [dict(date=d,open="09:30",close="16:00") for d in self.dates]
        with TemporaryDirectory() as tmp, patch.object(o,"CALENDAR",o.daily.digest(calendar)), patch.object(
                o.daily,"utc_now",return_value=o.daily.parse_timestamp("2027-01-06T21:16Z")):
            root = o.Path(tmp)
            o.daily.publish(root/o.daily.ROOT/"calendar.json",calendar)
            market = Mock(feed="sip")
            market.daily_bars_batch.return_value = self.raw
            first = o.report(root,market)
            self.assertEqual(first["missing"],3)
            self.assertEqual(o.report(root),first)
            market.daily_bars_batch.assert_called_once()
            o.daily.publish(root/o.ROOT/(self.dates[0]+".json"),dict(pins=["different"]))
            with self.assertRaisesRegex(ValueError,"Previously scored"):
                o.report(root)
