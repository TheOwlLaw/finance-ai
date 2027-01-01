from unittest import TestCase
from analysis.dbc_gap_review import parse_timestamp, MIN, bid_check, inspect


class GapAudit(TestCase):
    start = parse_timestamp("2026-12-29T17:00Z")

    def test_empty_is_unknown(self):
        a = self.start
        r = bid_check([],a,a+5*MIN,3,0,75)
        self.assertIsNone(r["Bid at or below stop"])
        self.assertEqual(r["Longest bid gap (s)"],300)
        bars = inspect(a,a+5*MIN,[],3,0,75)
        self.assertEqual(bars["Missing minutes"],6)
        self.assertIsNone(bars["At or below stop"])

    def test_closed_interval_and_invalid_quotes(self):
        a = self.start
        def q(i,p):
            return dict(t=(a+i*MIN).isoformat(),bp=p,ap=30,bs=1,**{"as":1})
        r = bid_check([q(0,30),q(2,0),q(5,25)],a,a+5*MIN,3,0,75)
        self.assertEqual(r["Valid bids"],2)
        self.assertTrue(r["Bid at or below stop"])
        self.assertEqual(r["Longest bid gap (s)"],300)
        with self.assertRaises(ValueError):
            bid_check([q(6,30)],a,a+5*MIN,3,0,75)
