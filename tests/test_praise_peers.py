from unittest import TestCase
from analysis.praise_peers import session, parse_timestamp, gaps, SYMBOLS


class PraisePeers(TestCase):
    def test_after_hours_and_late_receipt(self):
        days = [dict(date=d,open="09:30",close="16:00") for d in ("2026-12-15","2026-12-16")]
        start,end = session(days,parse_timestamp("2026-12-15T23:52Z"))
        self.assertEqual(start,parse_timestamp("2026-12-16T14:35Z"))
        self.assertEqual(end,parse_timestamp("2026-12-16T20:59:55Z"))
        self.assertEqual(session(days,parse_timestamp("2026-12-16T16:30Z"))[0],
                         parse_timestamp("2026-12-16T16:45Z"))
        with self.assertRaises(ValueError):
            session(days,parse_timestamp("2026-12-16T20:50Z"))

    def test_sector_move(self):
        result = gaps({s:dict(ask=100) for s in SYMBOLS},
                      {s:dict(bid=100 if s=="SPY" else 101) for s in SYMBOLS})
        self.assertAlmostEqual(result["vs SMH"],0)
        self.assertAlmostEqual(result["vs SPY"],9990/10010)
