from unittest import TestCase
from analysis.headline_peer_audit import measure, MIN, NAMES, parse_timestamp


class PeerAudit(TestCase):
    def setUp(self):
        self.t = parse_timestamp("2026-12-29T16:04Z")
        self.raw = {s:[dict(t=(self.t+i*MIN).isoformat(),o=100) for i in range(37)]
                    for s in NAMES+["SPY"]}

    def test_excludes_target_and_waits_one_minute(self):
        self.raw["NVDA"][5]["o"] = 103
        self.raw["NVDA"][36]["o"] = 99
        self.raw["AMD"][36]["o"] = 105
        self.raw["SPY"][36]["o"] = 103
        row = measure(self.raw,self.t)
        self.assertEqual(row["Next 30m vs peers (pp)"],-2)
        self.assertEqual(row["Next 30m vs SPY (pp)"],-4)

    def test_no_partial_peer_group(self):
        self.raw["AMD"].pop()
        self.assertIsNone(measure(self.raw,self.t))
