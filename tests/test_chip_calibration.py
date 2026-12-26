from unittest import TestCase
from analysis.chip_calibration import FUNDS, attach_growth, carry, walk


class CalibrationTests(TestCase):
    def test_current_outcome_never_trains_itself(self):
        flat = dict.fromkeys(FUNDS,1)
        prior = dict(first="2022", growth=flat, tail=flat, reversed=False,
                     lead=dict(SPY=.04,SOXX=.03),remaining=dict(SPY=.01,SOXX=.02))
        current = dict(prior, first="2023-01-03")
        changed = dict(current, reversed=True, remaining=dict(SPY=-.1,SOXX=-.1),
                       tail=dict(flat,NVDA=.8))
        a, = walk([prior,current],k=1)
        b, = walk([prior,changed],k=1)
        self.assertEqual(a[1:3],b[1:3])
        self.assertEqual(a[4],b[4])
        self.assertNotEqual(a[3],b[3])
        with self.assertRaises(ValueError):
            list(walk([prior,prior],k=1))

    def test_carry_keeps_overnight_and_requires_both(self):
        prices = {s:[dict(o=100,c=100) for _ in range(5)] for s in FUNDS}
        prices["NVDA"][1]["c"] = 120
        prices["NVDA"][2]["o"] = 90
        row = attach_growth({},list(range(5)),prices)
        self.assertAlmostEqual(row["tail"]["NVDA"],100/120)
        self.assertAlmostEqual(carry([row],dict(NVDA=1.1,SOXX=1,SPY=1)),2/3)
        self.assertAlmostEqual(carry([row],dict(NVDA=1.1,SOXX=.9,SPY=1)),1/3)
