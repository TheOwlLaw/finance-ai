import unittest
from unittest.mock import patch
from analysis.news_reversal_control import compare, n


class Controls(unittest.TestCase):
    def score(self, signals, results):
        sessions = [{"day": {}, "bars": dict.fromkeys(["A","B","SPY"], range(6)),
                     "quotes": {}} for _ in signals]
        with patch.object(n,"stamp",return_value=n.utc_now()), patch.object(
                n,"signal",side_effect=[x for pair in signals for x in pair*2]), patch.object(
                n,"result",side_effect=[dict(status="measured",stock_net_pp=x)
                                        if x is not None else dict(status="unpaired") for x in results]):
            return compare(sessions, ["A","B"], 4)

    def test_fixed_slots_and_best_day_removal(self):
        r = self.score([[-1,1],[0,0]], [2,-2])
        self.assertEqual((r["lag_pp"],r["lead_pp"],r["lag_ex_best"]),(.5,-.5,0))

    def test_unresolved_removes_both_sides(self):
        r = self.score([[-1,1],[1,-1]], [None,10,-2,2])
        self.assertEqual((r["paired"],r["unresolved_laggers"],r["lead_pp"]),(1,1,1))

    def test_no_matches(self):
        self.assertNotIn("lag_pp",self.score([[1,1]],[None,1]))
