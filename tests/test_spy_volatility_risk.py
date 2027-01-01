from unittest import TestCase
from analysis.spy_volatility_risk import compare,features,volatility


class RiskTests(TestCase):
    def test_feature_excludes_current_and_future(self):
        days = list(range(22))
        bars = {s:{d:dict(o=100,c=100) for d in days[:20]} for s in ("DBC","SPY")}
        blocks = [("test",[(20,True,False)])]
        self.assertFalse(features(days,bars,blocks)[20])
        bars["DBC"][19]["c"] = 120
        self.assertTrue(features(days,bars,blocks)[20])
        with self.assertRaises(ValueError):
            features(days,bars,blocks*2)
        with self.assertRaises(ValueError):
            volatility(days[:19],bars)

    def test_outcomes_do_not_update_same_block(self):
        history = [(i,False,i%2==0) for i in range(50)]
        flags = {i:False for i in range(52)}
        def replay(first):
            return list(compare([("past",history),("test",[(50,False,first),(51,False,True)])],flags))
        self.assertEqual(replay(True)[1],replay(False)[1])
        self.assertEqual(replay(True)[1][2],[.25]*4)
        with self.assertRaises(ValueError):
            list(compare([("past",history),("test",history)],flags))
