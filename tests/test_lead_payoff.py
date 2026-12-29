from unittest import TestCase
from analysis.lead_payoff import fit, forecast, schedule, evaluate


class LeadPayoff(TestCase):
    def test_ridge_and_outlier_model(self):
        model = fit([(0,"a","DBC",0,1),(0,"b","DBC",20,-2)])
        self.assertEqual(model,(-.5,1,-1))
        self.assertEqual(forecast([model,model,(100,0,0)],20),-1.5)

    def test_only_prior_closes_and_cash_preserved(self):
        days = list(range(130))
        prices = {s:{d:dict(c=100) for d in days} for s in ("DBC","SPY")}
        prices["DBC"][126]["c"] = 110
        prices["SPY"][128]["c"] = 125
        plan = dict(lookback=126,symbols=list(prices),kind="momentum")
        result = dict(schedule([(0,0,-1)],days,prices,plan))
        self.assertEqual(result,{127:("DBC",True),128:(None,False),129:("SPY",False)})

    def test_evaluation_compares_constant_and_zero(self):
        rows = [(k,"d","DBC",10,2) for k in range(21)]
        self.assertEqual(evaluate([(1,0,1)],rows),([0,1,2],21,21))
