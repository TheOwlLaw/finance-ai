from unittest import TestCase
from analysis.selector_quotes import needs
from analysis.selector_quote_results import adjusted, value


class SelectorQuoteTests(TestCase):
    def test_both_sides_of_rotation_and_exit(self):
        schedule = {"a":("DBC",False),"b":("DBC",False),"c":("QQQ",False)}
        self.assertEqual(needs([(["a","b","c","d"],schedule)]),
                         {"a":{"SPY","QQQ","DBC"},"c":{"DBC","QQQ"},"d":{"SPY","QQQ"}})
        prices = {"a":{"DBC":{"ask":10}},"c":{"DBC":{"bid":11},"QQQ":{"ask":20}},
                  "d":{"QQQ":{"bid":22}}}
        self.assertAlmostEqual(value(schedule,"d",prices,10),1.21*(.999/1.001)**2)

    def test_cash_and_adjustment(self):
        self.assertEqual(value({"a":(None,False)},"b",{},10),1)
        quote = dict(bid=100,ask=101)
        self.assertEqual(adjusted(quote,dict(o=100,c=110),dict(o=50,c=55)),
                         dict(bid=50,ask=50.5))
        with self.assertRaises(ValueError):
            adjusted(quote,dict(o=100,c=110),dict(o=50,c=60))
        with self.assertRaises(ValueError):
            adjusted(dict(bid=102,ask=101),dict(o=100,c=110),dict(o=50,c=55))
