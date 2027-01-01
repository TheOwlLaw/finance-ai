from unittest import TestCase
from analysis.chip_exits import report


class ChipExits(TestCase):
    def test_same_pairs_and_equal_days(self):
        rows = [("a","X",.3,dict(short=-1,long=3)),
                ("a","Y",-.4,dict(short=2,long=1)),
                ("a","Z",.4,None),
                ("b","X",.2,dict(short=1,long=-1))]
        r = report(rows,1)
        self.assertEqual((r["paired"],r["picks"],r["missed"]),(3,1,1))
        self.assertEqual(r["short"],-.25)
        self.assertEqual(r["late"],.75)
        self.assertEqual(r["change"],1)
        self.assertEqual(r["selection"],.25)
        self.assertEqual(r["weight"],.25)
        self.assertEqual(r["constant"],.125)
        self.assertEqual(r["timing"],.375)
        self.assertEqual(r["omit_timing"],(0,0))
        self.assertEqual(r["constant"]+r["timing"]+r["selection"],r["late"])
        self.assertEqual(r["omit_change"],(0,2))
        self.assertEqual(report(rows,-1)["selection"],-.25)

    def test_no_evidence_is_not_a_zero(self):
        self.assertIsNone(report([("a","X",.6,None)],1))
        r = report([("b","B",-.5,dict(short=1,long=-2))],-1)
        self.assertIsNone(r["selection"])
        self.assertIsNone(r["omit_late"])
        self.assertEqual(r["worse"],1)
