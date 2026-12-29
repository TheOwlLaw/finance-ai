from unittest import TestCase
from analysis.holding_feedback import feedback


class Feedback(TestCase):
    def test_skipped_picks_still_learn_and_no_future_closes(self):
        days = list(range(9))
        bars = {"SPY":{d:dict(o=100,c=100) for d in days[:-1]},
                "DBC":{d:dict(o=100,c=99 if d<5 else 101) for d in days[:-1]}}
        picks = {d:("DBC",False) for d in days}
        choices = feedback(days,bars,picks,1)
        self.assertEqual([v[0] for v in choices.values()],["DBC"]*5+["SPY"]*3+["DBC"])
        bars["DBC"][7]["c"] = 99
        revised = feedback(days,bars,picks,1)
        self.assertEqual(revised[8][0],"SPY")
        self.assertEqual(list(choices.values())[:-1],list(revised.values())[:-1])

    def test_other_leaders_and_cash_do_not_inherit_losses(self):
        days = list(range(7))
        bars = {s:{d:dict(o=100,c=p) for d in days} for s,p in [("SPY",100),("TLT",90)]}
        picks = {d:("TLT",False) for d in days}
        picks[5],picks[6] = (None,False),("DBC",False)
        self.assertEqual(feedback(days,bars,picks,1),picks)
