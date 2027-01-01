from datetime import datetime, timezone
import unittest

from finance_ai.headline_review import digest, display, named, windows


class HeadlineReviewTests(unittest.TestCase):
    def test_alias_boundaries(self):
        self.assertFalse(named('Polenergia Subsidiary Signs Agreement', ['PepsiCo']))
        self.assertFalse(named('Revised VisaNet terms', ['Visa']))
        self.assertTrue(named('SCHEDULE 13D - SILVERCORP METALS INC (Subject)', ['Silvercorp Metals Inc']))

    def test_review(self):
        dates = ['10','11','14','15','16','17','18']
        calendar = [dict(date='2026-12-'+d,open='09:30',close='16:00') for d in dates]
        now = datetime(2026,12,17,21,16,tzinfo=timezone.utc)
        prior = windows(calendar, '2026-12-18', now)
        with self.assertRaises(ValueError):
            windows(calendar, '2026-12-18', now.replace(minute=15))
        with self.assertRaises(ValueError):
            windows(calendar, '2026-12-18', now.replace(day=18))
        checks = {d['date']:dict(points=dict(Entry={},Recheck={},Exit={}),failures={}) for d in prior}
        checks[prior[0]['date']]['failures'] = dict(Entry='spread')
        row = dict(symbol='PEP',title='Other',cohort='comparison',named=False,asset='PepsiCo',checks=checks)
        data = dict(calendar=calendar,day='2026-12-18',checked=now.isoformat(),rows=[row])
        record = dict(payload=data,sha=digest(data))
        self.assertEqual(display(record)[0]['Prior quote passes'], '4/5')
        self.assertEqual(display(record)[0]['Issuer name'], 'Review required')
        row['named'] = True
        with self.assertRaises(ValueError):
            display(record)
