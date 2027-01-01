from unittest import TestCase
from analysis.mention_replay import events, replay, MIN, parse_timestamp


class ReplayTests(TestCase):
    def test_update_delay_and_close(self):
        t = parse_timestamp("2026-12-14T14:30Z")
        row = dict(created_at=t.isoformat(),updated_at=(t+11*MIN).isoformat(),
                   headline="Disney",symbols=["MS"])
        self.assertEqual(events([row],{"DIS"},t,t+50*MIN,1),{("DIS","outside"):t+13*MIN})
        self.assertFalse(events([row],{"DIS"},t,t+49*MIN,1))
        self.assertFalse(events([row],{"DIS"},t,t+390*MIN,5))

    def test_signed_and_missing(self):
        t = parse_timestamp("2026-12-14T14:30Z")
        bars = {s:[dict(t=(t+i*MIN).isoformat(),o=100) for i in range(37)] for s in ("DIS","SPY")}
        bars["DIS"][5]["o"] = 98
        bars["DIS"][36]["o"] = 99
        picks = {("DIS","direct"):t}
        self.assertAlmostEqual(next(replay(picks,bars))[2],1.)
        bars["SPY"].pop(10)
        self.assertIsNone(next(replay(picks,bars))[2])
