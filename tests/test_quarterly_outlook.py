import unittest

from finance_ai.quarterly_outlook import select


class QuarterlyOutlookTests(unittest.TestCase):
    def test_rollover_duplicate_and_conflict(self):
        days = ['2025-01-0' + str(i) for i in range(1, 10)]
        plan = dict(symbols=['AMD'], minimum_growth=.1, holding_sessions=5)

        def filing(day, period, *values):
            exhibits = [dict(content_hash=str(v), text_content=(
                f'For the {period}, AMD expects revenue to be approximately ${v} billion, plus or minus $300 million.'
            )) for v in values]
            return dict(symbol='AMD', form='8-K', items=['2.02'], filed_on=day,
                        accession=day, exhibits=exhibits)

        a = filing('2024-10-01', 'fourth quarter of 2024', 10)
        b = filing(days[0], 'first quarter of 2025', 11, 11)
        c = filing(days[1], 'second quarter of 2025', 13, 15)
        audit, signals = select([c, b, a], days, plan)
        self.assertEqual([r['status'] for r in audit], ['unpaired', 'selected', 'conflict'])
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]['entry_session'], days[2])
        self.assertEqual(signals[0]['primary_exit_session'], days[6])
        self.assertFalse(select([a, filing(days[0], 'second quarter of 2025', 15)], days, plan)[1])
