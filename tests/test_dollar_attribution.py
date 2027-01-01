from datetime import date, timedelta
from unittest import TestCase

from finance_ai.dollar_attribution import analyze, observations


class AttributionTests(TestCase):
    def test_next_open_to_21st_close_and_no_incomplete_window(self):
        days = [(date(2017,1,1)+timedelta(days=i)).isoformat() for i in range(43)]
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ('DBC','SPY','UUP')}
        bars['DBC'][days[21]]['c'] = 110
        bars['UUP'][days[21]]['c'] = 102
        bars['UUP'][days[22]]['c'] = 80
        bars['SPY'][days[22]]['o'] = 50
        bars['SPY'][days[42]]['c'] = 55
        row, = observations(days,bars,dict(kind='momentum',lookback=21,symbols=['DBC','SPY']))
        self.assertTrue(row['rising'])
        self.assertEqual((row['entry'],row['exit']),(days[22],days[42]))
        self.assertAlmostEqual(row['gap_pp'],10*.999/1.001)

    def test_spacing_precedes_split_and_unmatched_phases_excluded(self):
        rows = [dict(index=i,phase=i%21,rising=up,gap_pp=g)
                for i,up,g in [(0,True,-1),(1,False,100),(21,False,-4)]]
        stats = analyze(rows)
        self.assertEqual(stats['other']['n'],1)
        self.assertEqual(stats['phases'],1)
        self.assertEqual(stats['positive'],1)
        self.assertEqual(stats['rising_positive'],0)
        self.assertIsNone(analyze([])['rising_mean_median_pp'])
