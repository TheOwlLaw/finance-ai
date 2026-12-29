from unittest import TestCase
from analysis.selector_declines import episodes,curve


class Declines(TestCase):
    def test_exact_threshold_equal_peak_and_open_episode(self):
        values = [100,91,100,90,95,90,100,110,80,99]
        self.assertEqual(list(episodes(list(range(len(values))),values)),[(2,3,6),(7,8,None)])

    def test_nested_selloff_is_one_episode(self):
        values = [100,80,99,70,81,101]
        self.assertEqual(list(episodes(list(range(len(values))),values)),[(0,3,5)])

    def test_switch_charged_at_open_without_hypothetical_liquidation(self):
        bars = dict(SPY=[dict(o=100,c=101),dict(o=102,c=95)],QQQ=[dict(o=100,c=100),dict(o=50,c=55)])
        path = curve([0,1],bars,{0:("SPY",False),1:("QQQ",False)},10)
        self.assertAlmostEqual(path[0],1.01/1.001)
        self.assertAlmostEqual(path[1],1.02*1.1*.999/1.001**2)
