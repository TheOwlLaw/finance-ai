from unittest import TestCase
from analysis.named_execution import audit,p,n


class Execution(TestCase):
    def quote(self,age=1,ask=100.01):
        return {"bp":100,"ap":ask,"bs":1,"as":1,"t":(p.ENTRY-age*n.MIN/60).isoformat()}

    def check_row(self,stock,spy,entry=True):
        return audit(dict(AAPL=stock,SPY=spy),p.ENTRY,["AAPL"],entry)[0]

    def test_break_even(self):
        q = self.quote()
        row = self.check_row(q,q)
        self.assertEqual(row["Check"],"pass")
        self.assertAlmostEqual(row["Break-even bid ($)"]*.999/1.001,100.01,4)
        self.assertNotIn("Break-even bid ($)",self.check_row(q,q,False))

    def test_no_invalid_hurdles(self):
        for quote,reason in [(self.quote(7),"skew"),(self.quote(1,101),"spread"),(None,"unavailable")]:
            row = self.check_row(quote,self.quote())
            self.assertEqual(row["Check"],reason)
            self.assertNotIn("Break-even bid ($)",row)

    def test_benchmark_missing(self):
        self.assertEqual(self.check_row(self.quote(),None)["Check"],"benchmark")

    def test_future_and_stale(self):
        for age in (-1,0,16):
            with self.assertRaises(ValueError):
                self.check_row(self.quote(age),self.quote())
