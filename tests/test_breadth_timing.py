from unittest import TestCase
from analysis.breadth_timing import rotations, study


class BreadthTiming(TestCase):
    def test_rotation_keeps_mix_and_spreads(self):
        def row(pick,rsp,qqq):
            return dict(target=pick,entry={s:dict(ask=100) for s in ("RSP","QQQ")},
                        exit=dict(RSP=dict(bid=rsp),QQQ=dict(bid=qqq)))
        block = [row("RSP",110,100),row("QQQ",80,120),row("RSP",105,90)]
        actual,b,c = rotations(block,10)
        factor = (.999/1.001)**3
        self.assertAlmostEqual(actual,1.1*1.2*1.05*factor)
        self.assertAlmostEqual(b,1*.8*1.05*factor)
        self.assertAlmostEqual(c,1.1*.8*.9*factor)

    def test_incomplete_session_blocks_comparison(self):
        with self.assertRaises(ValueError):
            study([dict(status="unavailable")]*63)
        with self.assertRaises(ValueError):
            rotations([],0)
