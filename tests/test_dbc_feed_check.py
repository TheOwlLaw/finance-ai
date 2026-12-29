import unittest
from analysis.dbc_feed_check import START, SECOND, pair, summary


class FeedCheck(unittest.TestCase):
    def row(self,quotes,accepted=True):
        sample = dict(sampled=START.isoformat(),accepted=accepted,bid=28,gap=True)
        return pair([sample],quotes,dict(max_quote_age_seconds=15,max_spread_bps=15))[0]

    def quote(self,age,**changes):
        return {"t":(START-age*SECOND).isoformat(),"bp":28.01,"ap":28.02,"bs":1,"as":1,**changes}

    def test_no_lookahead(self):
        self.assertEqual(self.row([self.quote(15),self.quote(0,bp=28),self.quote(-1)])[1],28.01)
        self.assertIsNone(self.row([self.quote(15.01)])[1])

    def test_invalid_latest_does_not_fall_back(self):
        for change in [{"bs":0},{"ap":29},{"bp":29},{"ap":float("inf")}]:
            self.assertIsNone(self.row([self.quote(3),self.quote(1,**change)])[1])

    def test_order(self):
        with self.assertRaises(ValueError):
            self.row([self.quote(1),self.quote(2)])

    def test_coverage(self):
        stats = summary([self.row([self.quote(1)],False),self.row([]),self.row([self.quote(1)])])
        self.assertEqual(stats,dict(samples=3,paired=1,same=0,max_cents=1,
                                    sip_only=1,iex_only=1,gaps=3,extra_gap=1))
