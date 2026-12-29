from unittest import TestCase
from analysis.selector_call import comparison, OPEN, parse_timestamp


class SelectorCallTests(TestCase):
    def test_recorded_before_entry(self):
        result = comparison(dict(status="pending"),OPEN)
        self.assertEqual((result["target"],result["momentum"]),("QQQ","DBC"))
        self.assertNotIn("vs_spy",result)
        with self.assertRaises(ValueError):
            comparison(dict(status="scored"),OPEN)

    def test_common_benchmark_cancels(self):
        panel = dict(status="scored",gaps=dict(QQQ=-1.5,DBC=-3))
        result = comparison(panel,parse_timestamp("2027-01-29T12:00Z"))
        self.assertEqual((result["vs_spy"],result["vs_momentum"]),(-1.5,1.5))
