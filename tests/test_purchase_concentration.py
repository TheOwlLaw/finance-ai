from unittest import TestCase
from analysis.purchase_concentration import balanced


class PurchaseConcentration(TestCase):
    def test_equal_sessions_then_people_then_tickers(self):
        days = {"a":[("one",1),("one",3),("two",6)],"b":[("two",-2)]}
        self.assertEqual(balanced(days),(2,1))
        self.assertEqual(balanced(days,"two"),(1,2))
        self.assertEqual(balanced(days,"one"),(2,2))

    def test_no_remaining_session_is_not_zero_return(self):
        self.assertEqual(balanced({"a":[("one",3)]},"one"),(0,None))
