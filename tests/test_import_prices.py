import unittest
from datetime import date, timedelta
from finance_ai.import_prices import dates, sample, summary


class ReleaseTests(unittest.TestCase):
    def test_original_dates_only(self):
        self.assertEqual(dates(b'ximpim_10162026.htm ximpim_10162026.htm other_11172026.htm'),['2026-10-16'])

    def test_prior_controls_and_adjusted_gap(self):
        days = [(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(36)]
        prices = {s:{d:dict(o=100,c=100) for d in days} for s in ('DBC','SPY')}
        prices['DBC'][days[-1]]=dict(o=110,c=121)
        rows = sample([days[-1],days[-8]],days,prices)
        row = rows[-1]
        self.assertEqual(row['controls'],[days[-15],days[-22],days[-29]])
        self.assertAlmostEqual(row['gap_difference'],.1)
        self.assertAlmostEqual(row['intraday_difference'],.1)
        self.assertAlmostEqual(row['net_difference'],.1*.999/1.001)
        self.assertEqual(summary([row])['wins'],1)
        self.assertEqual(sample([days[10]],days,prices),[])
