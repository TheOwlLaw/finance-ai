from datetime import datetime, timezone
import unittest
from finance_ai.source_quality import summarize


class SourceQualityTests(unittest.TestCase):
    def test_missing_future_and_late_do_not_inflate_freshness(self):
        def row(time):
            return {'provider':'test','retrieved_at':'2026-12-15T12:00:00+00:00',
                    'published_at':time,'provider_time':None}
        result = summarize([row(None),row('2026-12-15T12:01:00+00:00'),
                            row('2026-12-15T11:00:00+00:00'),row('2026-12-15T11:59:00+00:00')])['test']
        self.assertEqual(result['within_window'],1)
        self.assertEqual(result['within_window_fraction_all_events'],.25)
        self.assertEqual(result['missing_source_time'],1)
        self.assertEqual(result['future_source_time'],1)
        self.assertEqual(result['late'],1)
        self.assertEqual(result['median_detection_seconds'],1830)


if __name__ == '__main__': unittest.main()
