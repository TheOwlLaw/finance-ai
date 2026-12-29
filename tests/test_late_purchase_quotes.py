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
        self.sources = [dict(symbol=s,url=s,speaker=s,published=q.START.isoformat(),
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
        self.assertEqual(r["labels"],2)
        self.assertFalse(r["unequal_weights"])
        self.assertAlmostEqual(r["equal_label_pp"],r["gap_pp"])
        self.assertAlmostEqual(r["gap_pp"],50*(.999/1.001-1))
        self.assertIn("XYZ",r["rejected"])

    def test_missing_exit(self):
        r = self.sample(True)
        self.assertEqual(r["status"],"unmeasured")
        self.assertIsNone(r["gap_pp"])
        self.assertNotIn("equal_label_pp",r)
        self.assertIn("ABC",r["exit_issues"])

    def test_weights_from_registered_receipts_only(self):
        rows = [dict(symbol=s,speaker=p) for s,p in [("A","X"),("B","X"),("C","Y")]]
        records = {r["symbol"]:q.digest(r) for r in rows}
        rows.append(dict(symbol="C",speaker="X"))
        def score(names,*args):
            return dict(gap_pp=3 if "C" in names else 0)
        with patch.object(q,"replay",side_effect=score):
            w = q.weighting(records,rows,None,None,{})
            self.assertEqual(w,dict(labels=2,unequal_weights=True,equal_label_pp=1.5))
            with self.assertRaises(ValueError):
                q.weighting(records,rows[1:],None,None,{})
        result = q.comparison([dict(status="measured",gap_pp=1,**w),
                               dict(status="measured",gap_pp=10),dict(status="pending")])
        self.assertEqual(result,dict(days=1,changed=1,ticker=1,label=1.5))
        self.assertIsNone(q.comparison([]))
