from unittest import TestCase
from unittest.mock import Mock
from analysis.news_retry import check, n, timedelta


class RetryTests(TestCase):
    def setUp(self):
        self.t = n.parse_timestamp("2026-12-29T16:04Z")
        self.a,self.b = (self.t+i*n.MIN for i in (50,80))
        self.raw = dict(first=self.quotes(self.a),last=self.quotes(self.b))

    def quotes(self,at):
        q = dict(t=(at-timedelta(seconds=1)).isoformat(),bp=100,ap=100,bs=1,**{"as":1})
        return dict(COST=q.copy(),SPY=q.copy())

    def test_valid_prices_never_replaced(self):
        fetch = Mock()
        result = check("COST",self.t,self.raw,fetch)
        fetch.assert_not_called()
        self.assertEqual(result["status"],"original")

    def test_entry_retried_before_exit_and_only_once(self):
        self.raw["first"]["COST"]["t"] = (self.a-timedelta(seconds=8)).isoformat()
        self.raw["last"] = {}
        fetch = Mock(return_value={})
        result = check("COST",self.t,self.raw,fetch)
        fetch.assert_called_once_with(self.a+timedelta(seconds=15))
        self.assertEqual(result,dict(status="failed first",failures={"first":"skew"}))

    def test_independent_fixed_delays(self):
        fetch = Mock(side_effect=self.quotes)
        result = check("COST",self.t,dict(first={},last={}),fetch)
        self.assertEqual(result["status"],"recovered")
        self.assertLess(result["net"],0)
        self.assertEqual([c.args[0] for c in fetch.call_args_list],
                         [v+timedelta(seconds=15) for v in (self.a,self.b)])
