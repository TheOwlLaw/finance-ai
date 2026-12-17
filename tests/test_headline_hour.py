from unittest import TestCase
from finance_ai.headline_hour import check, parse_timestamp, timedelta


class HourTests(TestCase):
    def setUp(self):
        self.start = parse_timestamp('2026-12-17T14:30:00Z')
        self.row = dict(session='2026-12-17', symbol='V', cohort='comparison',
                        recorded='2026-12-17T14:15:00Z')
        self.bars = {s:[dict(t=(self.start+timedelta(minutes=m)).isoformat(), o=p)
                        for m,p in zip((0,5,60),values)]
                     for s,values in [('V',(100,102,102)),('SPY',(100,100,100))]}

    def test_controls_and_missing(self):
        self.bars['SPY'].pop(1)
        row, = check([self.row,dict(self.row,session='duplicate')],self.start,self.bars)
        self.assertAlmostEqual(row['0m_vs_SPY_pp'],102*999/1001-100,places=3)
        self.assertIsNone(row['5m_vs_SPY_pp'])
        self.assertIsNone(row['0m_vs_XLF_pp'])

    def test_late_and_duplicates(self):
        with self.assertRaises(ValueError):
            check([dict(self.row,recorded='2026-12-17T14:15:01Z')],self.start,self.bars)
        self.bars['V'].append(self.bars['V'][0])
        with self.assertRaises(ValueError):
            check([self.row],self.start,self.bars)
