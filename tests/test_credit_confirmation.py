from unittest import TestCase
from analysis.credit_confirmation import choose


class Confirmation(TestCase):
    def test_prior_closes_and_vote_threshold(self):
        days = list(range(128))
        bars = {s:{d:dict(c=100) for d in days} for s in ("HYG","IEI","SPY")}
        bars["HYG"][121]["c"] = 102
        self.assertEqual(choose(days,bars,126),("SPY","IEF","SPY"))
        bars["HYG"][105]["c"] = 101
        self.assertEqual(choose(days,bars,126),("IEF","IEF","IEF"))
        bars["SPY"][127]["c"] = 120
        self.assertEqual(choose(days,bars,126)[0],"IEF")
        bars["SPY"][126]["c"] = 101
        self.assertEqual(choose(days,bars,126),("SPY","SPY","IEF"))
        with self.assertRaises(ValueError):
            choose(days,bars,125)
