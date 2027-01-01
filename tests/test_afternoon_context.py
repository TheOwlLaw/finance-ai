from unittest import TestCase
from analysis.afternoon_context import context


class AfternoonContext(TestCase):
    def test_overlapping_groups_and_removal(self):
        def row(n,g):
            return dict(status="measured",leaders=n,returns=dict(SPY=0,QQQ=.01,RSP=g))
        a,b,c,d = context([row(5,1),row(6,0),row(9,.01),row(10,-.005),dict(status="missing")],9)
        self.assertEqual(a["Sessions"],3)
        self.assertEqual(c["Sessions"],2)
        self.assertEqual(c["Mean gap (bp)"],25)
        self.assertEqual(c["Without best (bp)"],-50)
        self.assertEqual(d["RSP wins"],0)

    def test_no_comparable_days(self):
        self.assertIsNone(context([],9)[0]["Mean gap (bp)"])
