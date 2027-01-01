from unittest import TestCase
from analysis.momentum_entry import first_pair, relative_open


class EntryReplay(TestCase):
    def test_legacy_windows_capture_accepts_description_only(self):
        import json
        from analysis.momentum_entry import matches_plan, digest
        raw = json.dumps(dict(limit=15, limitations=["5–15 minutes"]), ensure_ascii=False).encode()
        legacy = digest(json.loads(raw.decode("cp1252")))
        self.assertTrue(matches_plan(legacy, raw))
        self.assertTrue(matches_plan(digest(json.loads(raw)), raw))
        self.assertFalse(matches_plan(legacy, raw.replace(b'"limit": 15', b'"limit": 20')))

    def test_first_synchronized_recheck(self):
        legs = {s: dict(status=["ok"]*8, observations=[
            [99, 100, "2026-12-18T14:35:00Z"] for _ in range(8)]) for s in ("DBC", "SPY")}
        self.assertEqual(first_pair(legs, 10), 5)
        legs["DBC"]["observations"][0][2] = "2026-12-18T14:34:49Z"
        legs["SPY"]["status"][6] = "spread"
        self.assertEqual(first_pair(legs, 10), 7)
        legs["DBC"]["status"][7] = "missing"
        self.assertIsNone(first_pair(legs, 10))
        legs["SPY"]["observations"].pop()
        with self.assertRaises(ValueError):
            first_pair(legs, 10)

    def test_open_drift_uses_asks_and_spy(self):
        bars = {s: {"day": {"o": 100}} for s in ("DBC","SPY")}
        iex = {s: {"observations": [[98, v]]} for s,v in (("DBC",101),("SPY",102))}
        self.assertAlmostEqual(relative_open(iex, bars, "day"), -100)
