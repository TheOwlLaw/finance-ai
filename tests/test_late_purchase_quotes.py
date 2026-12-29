from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from analysis import late_purchase_quotes as q


class QuoteStudy(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.day = dict(date="2026-12-30",open="09:30",close="16:00")
        self.cutoff = q.START+timedelta(hours=19)
        self.now = q.stamp(self.day,"close")+timedelta(minutes=16)
        self.sources = [dict(symbol=s,url=s,published=q.START.isoformat(),
                        observed=(q.START+timedelta(hours=10)).isoformat()) for s in ("ABC","XYZ")]
        q.publish(self.folder/"2026-12-30.call.json",dict(date=self.day["date"],policy=q.POLICY,
                  records=q.select(self.sources,q.START,self.cutoff),checked=self.cutoff.isoformat()))

    def run_check(self, write=False):
        return q.check(self.folder,self.day,q.START,self.cutoff,self.sources,self.now,write)

    def test_no_retroactive_call(self):
        self.assertEqual(self.run_check()["status"],"due")
        self.sources.pop()
        with self.assertRaises(ValueError):
            self.run_check()

    def sample(self, missing):
        def latest(market,t,names):
            row = {"t":(t-timedelta(seconds=1)).isoformat(),"bp":100,"ap":100,"bs":1,"as":1}
            if missing and t == q.stamp(self.day,'close')-timedelta(seconds=5):
                return {"SPY":row}
            return {"ABC":row,"SPY":row}
        with patch.object(q,"clients",return_value=(None,None)), patch.object(q,"checked_time",return_value=self.now), patch.object(q,"latest",side_effect=latest) as fetch, patch.object(q,"utc_now",return_value=self.now):
            result = self.run_check(True)
            self.assertEqual(self.run_check(),result)
            self.assertEqual(fetch.call_count,2)
            return result

    def test_cash_weight_and_replay(self):
        r = self.sample(False)
        self.assertEqual(r["entered"],1)
        self.assertAlmostEqual(r["gap_pp"],50*(.999/1.001-1))
        self.assertIn("XYZ",r["rejected"])

    def test_missing_exit(self):
        r = self.sample(True)
        self.assertEqual(r["status"],"unmeasured")
        self.assertIsNone(r["gap_pp"])
        self.assertIn("ABC",r["exit_issues"])
