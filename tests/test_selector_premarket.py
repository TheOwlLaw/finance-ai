from unittest import TestCase
from analysis.selector_premarket import classify, relative


class PremarketTests(TestCase):
    def test_spreads_and_skew(self):
        def pair(price, second=59):
            q = dict(bid=100,ask=100.01,time="2026-12-29T14:08:59Z")
            return {"SPY":q,"QQQ":dict(bid=price,ask=price+.01,time=f"2026-12-29T14:08:{second}Z")}
        self.assertEqual(classify(pair(100),pair(100.01)),"overlap")
        self.assertEqual(classify(pair(100),pair(101,54)),"ahead")
        self.assertEqual(classify(pair(100),pair(99)),"behind")
        self.assertEqual(classify(pair(100,53),pair(101)),"missing")

    def test_execution_after_signal(self):
        first = {"SPY":{"ask":100},"QQQ":{"ask":200}}
        last = {"SPY":{"bid":102},"QQQ":{"bid":206}}
        self.assertAlmostEqual(relative(first,last,10),9990/10010)
from unittest.mock import patch
from analysis.selector_premarket_call import decision, comparison, OPEN


class ForwardTests(TestCase):
    def test_only_final_signal(self):
        early = dict(Fund="QQQ", **{"Time UTC":"13:30","Relative to SPY":"Behind"})
        self.assertEqual(decision([early],OPEN),"Unavailable")
        for label,pick in [("Ahead","QQQ"),("Overlapping spreads","QQQ"),("Behind","SPY"),("No qualifying pair","Unavailable")]:
            last = {"Fund":"QQQ","Time UTC":"14:09","Relative to SPY":label}
            self.assertEqual(decision([early,last],OPEN),pick)

    @patch("analysis.selector_premarket_call.report")
    def test_scoring(self, mock):
        mock.return_value = [{"Fund":"QQQ","Time UTC":"14:09","Relative to SPY":"Behind"}]
        rows = [{"Status":"Measured","Session":"a","QQQ vs SPY (pp)":-1.2},{"Status":"Pending"}]
        pick,results = comparison(None,OPEN,rows)
        self.assertEqual(pick,"SPY")
        self.assertEqual(len(results),1)
        self.assertEqual(results[0]["vs original QQQ (pp)"],1.2)
