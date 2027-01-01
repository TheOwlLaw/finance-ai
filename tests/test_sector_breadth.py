import unittest

from finance_ai.sector_breadth import weekly_positions


class SectorBreadthTests(unittest.TestCase):
    def test_holiday_week_uses_prior_close_and_holds_decision(self):
        sessions = ['2026-01-15', '2026-01-16', '2026-01-20', '2026-01-21', '2026-01-26']
        prices = {
            'ABC': {day: {'c': close} for day, close in zip(sessions, [10, 12, 1, 1, 99])},
            'DEF': {day: {'c': close} for day, close in zip(sessions, [10, 12, 1, 1, 99])},
        }
        positions = weekly_positions(sessions, prices, ['ABC', 'DEF'], ('2026-01-20', '2026-01-26'), 2, 2)
        self.assertEqual(positions, {
            '2026-01-20': (False, '2026-01-16'),
            '2026-01-21': (False, '2026-01-16'),
            '2026-01-26': (True, '2026-01-21'),
        })
