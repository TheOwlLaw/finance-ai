from datetime import datetime, timezone
from unittest import TestCase

from analysis.dbc_entry_cost import opportunities, attempts


class EntryCostTests(TestCase):
    def test_age_delay_and_deadline(self):
        start = datetime(2026,12,14,14,35,tzinfo=timezone.utc)
        q = dict(t=start.isoformat(),bp=99.95,ap=100.05)
        plan = dict(max_quote_age_seconds=15,max_spread_bps=15)
        values = opportunities([q],start,20,plan,5)
        self.assertEqual(list(values),list(range(1,11)))
        self.assertAlmostEqual(values[1],5)
        self.assertEqual(list(opportunities([q],start,7,plan,5)),[1])
        self.assertFalse(opportunities([dict(q,ap=102)],start,20,plan,5))

    def test_first_joint_opportunity_by_phase(self):
        a = {0:1, 2:3, 3:4, 4:5}
        b = {2:6, 3:7, 4:8}
        self.assertEqual(attempts(a,b,2),[(2,3,6),(3,4,7)])
