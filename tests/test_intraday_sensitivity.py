from datetime import datetime, timedelta, timezone
import unittest

from finance_ai.intraday_sensitivity import common_mark, sensitivity


class SensitivityTests(unittest.TestCase):
    def test_common_minute_excludes_unfinished_and_older_prices(self):
        end = datetime(2026,12,16,18,tzinfo=timezone.utc)
        def bar(age):
            return dict(t=(end-timedelta(minutes=age)).isoformat(), c=100+age, v=1)
        data = dict(A=[bar(2),bar(1),bar(0)], B=[bar(2),bar(0)])
        def check():
            return common_mark(data, ['A','B'],end,end-timedelta(hours=1))
        self.assertEqual(check()[1],dict(A=102,B=102))
        data['B'] = [bar(6)]
        data['A'].append(bar(6))
        with self.assertRaisesRegex(ValueError,'common minute'):
            check()
        data['B'] = [bar(2),bar(2)]
        with self.assertRaisesRegex(ValueError,'timestamp'):
            check()

    def test_zero_floor_runner_up_and_roll_effect(self):
        plan = dict(kind='momentum',lookback=2,symbols=['A','B'])
        history = dict(A=[105,100,107,110],B=[100,100,100,99])
        result = sensitivity(history,plan)
        self.assertAlmostEqual(result['move_to_boundary'],100/110-1)
        self.assertAlmostEqual(sum(result['breakdown'].values()),.10)
        self.assertAlmostEqual(result['breakdown']['price_effect'],.03)
        history['B'][-1] = 105
        self.assertAlmostEqual(sensitivity(history,plan)['move_to_boundary'],105/110-1)
        history['B'][-1] = history['A'][-1] = 100
        self.assertIsNone(sensitivity(history,plan)['target'])
