from unittest import TestCase
from analysis.entry_feeds import differences


class FeedTests(TestCase):
    def test_relative_premium_and_no_substitution(self):
        def point(dbc,spy):
            return {"DBC":dict(bp=99,ap=dbc),"SPY":dict(bp=199,ap=spy)}
        a = {0:point(100,200),1:point(100.02,200.02)}
        b = {1:point(100,200),2:point(100,200)}
        row, = differences(a,b)
        self.assertAlmostEqual(row["dbc"],2)
        self.assertAlmostEqual(row["spy"],1)
        self.assertAlmostEqual(row["relative"],1)
        self.assertAlmostEqual(row["midpoint"],10000*(.01/99.5-.01/199.5))
        self.assertEqual(list(differences(a,{})),[])
