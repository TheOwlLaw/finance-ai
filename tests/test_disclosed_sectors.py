from datetime import timedelta
from unittest import TestCase
from analysis.disclosed_sectors import attribute, q


class SectorTest(TestCase):
    def test_cash_matches_and_missing_active_quote_fails(self):
        def quotes(t,value):
            return dict(t=(t-timedelta(seconds=1)).isoformat(),bp=value,ap=value,bs=1,**{"as":1})
        stocks = dict(result=dict(rejected={"B":"spread"},gap_pp=2),
                      raw=dict(first={"SPY":quotes(q.ENTRY,100)},last={"SPY":quotes(q.END,101)}))
        funds = dict(first={"XLF":quotes(q.ENTRY,100)},last={"XLF":quotes(q.END,104)})
        picks = {"A":"XLF","B":"XLK"}
        score = attribute(picks,stocks,funds)
        self.assertAlmostEqual(score["peer_pp"],1)
        self.assertAlmostEqual(score["residual_pp"],1)
        funds["last"].clear()
        with self.assertRaises(ValueError):
            attribute(picks,stocks,funds)
