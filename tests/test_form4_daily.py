import unittest
from finance_ai.form4_daily import register, score, digest, parse_timestamp


class DailyTest(unittest.TestCase):
    def test_missing_sessions_excludes_cash_and_holidays(self):
        from pathlib import Path
        from finance_ai.form4_daily import missing_sessions
        root = Path(__file__).resolve().parents[1]
        frozen = [{"Session": "2026-12-21", "Picks": "Cash"}]
        def gaps(when):
            return missing_sessions(root, frozen, parse_timestamp(when))
        self.assertEqual(gaps("2026-12-24T14:14:59Z"), ["2026-12-22", "2026-12-23"])
        self.assertEqual(gaps("2026-12-24T14:15:00Z"), gaps("2026-12-27T23:00:00Z"))
        self.assertEqual(gaps("2026-12-27T23:00:00Z")[-1], "2026-12-24")

    def test_cutoff_and_incomplete(self):
        day = dict(date='2026-12-18', open='09:30')
        t = '2026-12-18T12:00:00+00:00'
        screen = dict(session=day['date'], checked=t, picks={}, rows=[])
        self.assertEqual(register(screen, day, parse_timestamp(t))['targets'], [])
        with self.assertRaises(ValueError):
            register(screen, day, parse_timestamp(t.replace('12:00','14:15')))
        screen['picks']['ABC'] = {'1':t}
        with self.assertRaises(ValueError):
            register(screen, day, parse_timestamp(t))

    def test_returns(self):
        call = dict(targets=[])
        q = dict(time='2026-12-18T14:35:00Z', bid=99.99, ask=100)
        missing = dict(error='missing')
        entry = dict(SPY=q, ABC=missing, DEF=missing)
        end = entry.copy()
        quotes = dict(registration=digest(call), entry=entry, exit=end)
        self.assertEqual(score(call, quotes)['status'], 'No qualifiers')
        call = dict(targets=['ABC','DEF'])
        with self.assertRaises(ValueError):
            score(call, quotes)
        quotes['registration'] = digest(call)
        self.assertEqual(score(call, quotes)['status'], 'Entries failed')
        entry['ABC'] = q
        self.assertNotIn('gap', score(call, quotes))
        end['ABC'] = dict(q, bid=102, ask=102.01)
        self.assertAlmostEqual(score(call, quotes)['gap'], 1.01)
