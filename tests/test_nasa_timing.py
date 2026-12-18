from unittest import TestCase
from finance_ai.nasa_timing import match, timing
from finance_ai.timeutils import parse_timestamp


class TimingTests(TestCase):
    def setUp(self):
        self.calendar = [dict(date='2026-12-'+d, open='09:30', close='16:00') for d in ('08','09')]
        self.modified = parse_timestamp('2026-12-08T21:00:35Z')

    def test_requires_same_issuer_project_and_action(self):
        story = dict(headline='NASA awards Rocket Lab Geospace contract',symbols=['RKLB'],
                     created_at='2026-12-08T23:01:56Z')
        def check(row):
            return match([row],'RKLB','Rocket Lab','Geospace')
        self.assertIsNone(check(dict(story,symbols=['OTHER'])))
        self.assertIsNone(check(dict(story,headline='Rocket Lab awarded other contract')))
        self.assertIsNone(check(dict(story,headline='Rocket Lab discusses Geospace')))
        news = check(story)
        result = timing(self.calendar,self.modified,news)
        self.assertEqual(result['session'],'2026-12-09')
        self.assertTrue(result['news_ready_by_open'])

    def test_revision_and_absence_are_distinct(self):
        row = dict(headline='Bank awarded contract for project',symbols=['ABC'],
                   created_at='2026-12-08T23:01:56Z',updated_at='2026-12-09T14:20:00Z')
        news = match([row],'ABC','Bank','project')
        result = timing(self.calendar,self.modified,news)
        self.assertTrue(result['news_before_open'])
        self.assertFalse(result['news_ready_by_open'])
        self.assertIsNone(timing(self.calendar,self.modified,None)['news_before_open'])

    def test_announcement_inside_lead_time_skips_open(self):
        at = parse_timestamp('2026-12-08T14:15:00Z')
        self.assertEqual(timing(self.calendar,at,None)['session'],'2026-12-08')
        late = parse_timestamp('2026-12-08T14:15:01Z')
        self.assertEqual(timing(self.calendar,late,None)['session'],'2026-12-09')
