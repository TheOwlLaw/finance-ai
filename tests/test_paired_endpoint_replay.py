from unittest import TestCase
from analysis.paired_endpoint_replay import strength, n


class Endpoints(TestCase):
    def test_missing_interior_and_later_price(self):
        t = n.parse_timestamp("2026-12-29T16:04Z")
        def bar(i,p):
            return dict(t=(t+i*n.MIN).isoformat(),o=p)
        raw = dict(SPY=[bar(0,100),bar(5,101)],ABC=[bar(0,100),bar(5,102),bar(36,5)])
        self.assertAlmostEqual(strength(raw,"ABC",t),1)
        raw["ABC"].pop(1)
        with self.assertRaises(ValueError):
            strength(raw,"ABC",t)

    def test_duplicate(self):
        t = n.parse_timestamp("2026-12-29T16:04Z")
        with self.assertRaisesRegex(ValueError,"sequence"):
            strength({"ABC":[dict(t=t.isoformat(),o=1)]*2},"ABC",t)
