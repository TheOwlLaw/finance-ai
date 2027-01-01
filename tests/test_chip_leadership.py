import unittest
from finance_ai.chip_leadership import FUNDS, net, replay


class ChipLeadershipTests(unittest.TestCase):
    def test_costs_only_on_turnover(self):
        blocks = [dict(QQQ=1., SPY=1.)]*2
        fee = .999/1.001
        self.assertAlmostEqual(net(blocks,['SPY','SPY'],10),fee-1)
        self.assertAlmostEqual(net(blocks,['SPY','QQQ'],10),fee**2-1)

    def test_prior_close_and_switch_at_open(self):
        days = [str(100+i) for i in range(106)]
        prices = {s:{d:dict(o=100.,c=100.) for d in days} for s in FUNDS}
        prices['SOXX'][days[63]]['c'] = 110
        prices['SOXX'][days[64]]['c'] = 90
        prices['QQQ'][days[85]]['o'] = 120
        prices['SPY'][days[-1]]['c'] = 105
        result = replay(days,prices,days[64],'999',0,0)
        self.assertEqual(result['picks'],['QQQ','SPY'])
        self.assertAlmostEqual(result['rule'],.26)
        self.assertAlmostEqual(result['equal'],.025)
        self.assertAlmostEqual(result['shifted'],1/1.2-1)
