from unittest import TestCase
from analysis.selector_delay import targets,compare,verdict


class Delay(TestCase):
    def setUp(self):
        self.days = [f"{i:03d}" for i in range(42)]
        self.rows = [dict(rule="Momentum",momentum="GLD",target="GLD"),
                     dict(rule="QQQ",target="QQQ",momentum="DBC",start="000",end="020"),
                     dict(rule="QQQ",target="QQQ",momentum=None,start="021",end="041")]
        self.choices = targets(self.rows)

    def test_previous_rule_current_leader(self):
        self.assertEqual([r["delayed"] for r in self.choices],["DBC","QQQ"])

    def test_pending(self):
        self.assertEqual(targets(self.rows[:1]+[{}]),[])
        self.assertEqual(verdict(self.choices[:1],[]),"Pending")

    def test_no_difference(self):
        self.rows[0]["rule"]="QQQ"
        self.assertIn("Inconclusive",verdict(targets(self.rows),[dict(bps=10),dict(bps=30)]))

    def test_continuous(self):
        bars = {s:{d:dict(o=100,c=100) for d in self.days} for s in ("SPY","QQQ","DBC")}
        for d in self.days[21:]:
            bars["QQQ"][d]=dict(o=110,c=110)
        scores = compare(self.days,bars,self.choices,[10,30])
        self.assertAlmostEqual(scores[0]["current"],100*(1.1*.999/1.001-1))
        self.assertEqual(verdict(self.choices,scores),"Passed")
        scores[1]["SPY"]=scores[1]["current"]
        self.assertEqual(verdict(self.choices,scores),"Did not pass")

    def test_missing_session(self):
        with self.assertRaises(ValueError):
            compare(self.days[1:],{},self.choices,[10,30])
