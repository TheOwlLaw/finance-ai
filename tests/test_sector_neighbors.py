import unittest
from finance_ai.sector_neighbors import continuous, predict, features


class NeighborTests(unittest.TestCase):
    def test_unfinished_outcome_cannot_change_pick(self):
        history = [dict(day=i,end=i+1,point=(i,),returns=dict(SPY=0,DBC=i,IEF=-1))
                   for i in range(37)]
        result = predict(history,36,(36,))
        self.assertEqual(result['neighbors'],list(range(35,23,-1)))
        self.assertEqual(result,predict(history[:-1],36,(36,)))
        self.assertEqual(result['target'],'DBC')
        history[0]['end'] = 2
        with self.assertRaises(ValueError):
            predict(history,36,(36,))

    def test_feature_cutoff(self):
        sectors = list('ABCDEFGHI')
        prices = {s:{i:dict(c=100+i) for i in range(50)} for s in sectors+['SPY','HYG','LQD']}
        actual = features(list(range(51)),prices,sectors,49)
        self.assertEqual(actual[:2],(9,9))
        self.assertAlmostEqual(actual[2],149/144-1)
        self.assertEqual(actual[-1],0)

    def test_overnight_switch_and_cost(self):
        tests = [dict(target=s,entry=i,end=i+1) for i,s in enumerate(['SPY','SPY','IEF'])]
        prices = {'SPY':{0:dict(o=100),2:dict(o=110)},'IEF':{2:dict(o=50),3:dict(c=60)}}
        result = continuous(tests,prices,10)
        self.assertEqual(result['switches'],1)
        self.assertAlmostEqual(result['carried'],1.1*1.2*(999/1001)**2-1)
