from unittest import TestCase
from analysis.leader_session_controls import controls, evaluate


class ControlTests(TestCase):
    def test_same_winner_and_same_turnover(self):
        rows = [("DBC",True),("DBC",False),("GLD",False),("DBC",False),("DBC",True)]
        self.assertCountEqual(list(controls(rows)),[
            ("DBC","SPY","GLD","DBC","SPY"),
            ("SPY","DBC","GLD","SPY","DBC")])

    def test_no_peer_when_turnover_changes(self):
        self.assertFalse(list(controls([("DBC",False),("DBC",True),("SPY",False)])))

    def test_prefers_avoiding_loss(self):
        dates = list(range(62))
        picks = {i:("DBC",i<21) for i in dates}
        bars = {s:{i:dict(o=100 if s=="SPY" or i<21 else 99,c=100)
                   for i in dates} for s in ("DBC","SPY")}
        n,wins,metrics = evaluate(dates,bars,picks)
        self.assertEqual((n,wins),(21,21))
        self.assertEqual(metrics[2:],[1,1])
