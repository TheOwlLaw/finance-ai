from unittest import TestCase
from analysis.selector_votes import votes,plurality
from analysis.rule_selection import select


class VoteTests(TestCase):
    def test_recent_tiebreak_only_among_leaders(self):
        self.assertEqual(plurality(["QQQ","SPY","SPY","QQQ","Momentum"]),"QQQ")
        with self.assertRaises(ValueError):
            plurality([])

    def test_matches_daily_accounting_before_entry(self):
        days = list(range(29))
        bars = {s:{i:dict(o=100+i*n,c=101+i*n) for i in days}
                for n,s in enumerate(("SPY","QQQ","DBC"),1)}
        picks = {i:("DBC" if i%3 else None,False) for i in days}
        results = dict(votes(days,bars,picks,2,10))
        self.assertEqual(list(results),list(range(24,30)))
        for i,name in results.items():
            self.assertEqual(name,select(days[i-24:i],bars,picks,2,10))
        bars["SPY"][24]["c"] = 10000
        self.assertEqual(dict(votes(days,bars,picks,2,10))[24],results[24])
