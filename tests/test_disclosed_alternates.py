from unittest import TestCase
from analysis.disclosed_alternates import summarize, QUERY, END, timedelta


class AlternateReceipts(TestCase):
    def test_first_saved_and_prior_only(self):
        pub = END-timedelta(days=2)
        def sample(hours):
            t = (pub+timedelta(hours=hours)).isoformat()
            hit = dict(speaker="Rep. Doe",symbol="ABC",published=pub.isoformat(),received=t)
            return dict(anchor=t,query=QUERY,diagnostics=dict(other=[hit]))
        rows = [sample(3),sample(2)]
        prior = dict(symbol="ABC",speaker="Rep. Doe",published=pub.isoformat())
        late = dict(prior,observed=sample(3)["anchor"])
        early = dict(prior,observed=sample(1)["anchor"])
        row, = summarize(rows,[late],END)
        self.assertEqual(row["Age at receipt (h)"],2)
        self.assertEqual(row["Prior coverage"],"No earlier ticker match")
        self.assertEqual(summarize(rows,[early],END)[0]["Prior coverage"],"Same name and publication time")
        with self.assertRaises(ValueError):
            summarize(rows,[],pub)
