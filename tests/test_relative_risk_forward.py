from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch,Mock
from analysis import relative_risk_forward as r


class RelativeRiskTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        dates = [f"2026-12-{i:02}" for i in range(10,31)]
        calendar = [dict(date=x,open="09:30",close="16:00") for x in dates]
        r.d.publish(self.root/r.d.ROOT/"calendar.json",calendar)
        self.market = Mock(feed="sip")
        self.market.daily_bars_batch.return_value = {}
        self.market.adjusted_minutes_batch.return_value = {"SPY":[]}
        for obj,key,val in [(r,"CALENDAR",r.d.digest(calendar)),(r,"FIRST","2026-12-29a"),
                            (r,"inputs",lambda *args:r.predict(False,False))]:
            p = patch.object(obj,key,val)
            p.start()
            self.addCleanup(p.stop)

    def test_late_receipt_cannot_register(self):
        times = [r.d.parse_timestamp("2026-12-30T"+t+"Z") for t in ("14:29","14:30")]
        with patch.object(r.d,"utc_now",side_effect=times):
            self.assertEqual(r.review(self.root,self.market)["missed"],1)
        self.assertFalse((self.root/r.ROOT/"2026-12-30.json").exists())

    def test_same_outcome_scored_and_replayed(self):
        with patch.object(r.d,"utc_now",return_value=r.d.parse_timestamp("2026-12-30T14:29Z")):
            self.assertEqual(r.review(self.root,self.market)["pending"],1)
        self.market.adjusted_minutes_batch.return_value = {
            s:[dict(t="2026-12-30T14:35Z",o=100),dict(t="2026-12-30T20:50Z",o=price)]
            for s,price in [("DBC",102),("SPY",100)]}
        with patch.object(r.d,"utc_now",return_value=r.d.parse_timestamp("2026-12-30T21:08Z")):
            result = r.review(self.root,self.market)
            self.assertEqual(result,r.review(self.root))
            self.assertEqual(result["scored"],1)
            for row,p in zip(result["rows"],r.predict(False,False)):
                self.assertAlmostEqual(row["Mean squared error"],(1-p)**2)

    def test_missing_input_is_not_low_risk(self):
        with self.assertRaises(ValueError):
            r.predict(None,False)
