from unittest import TestCase
from analysis.news_sessions import session, MIN, parse_timestamp


class NewsSessions(TestCase):
    def test_deadline_and_early_close(self):
        t = parse_timestamp("2026-12-24T14:30Z")
        end = t+210*MIN
        result = session(t,end,[t-MIN,t+15*MIN,end],
                         [(t,t+15*MIN),(end-MIN,end),(end,end)])
        self.assertEqual(result,dict(polls=1,minutes=210,covered=16,
                                     articles=2,timely=1,after_close=1))

    def test_missing_collection_is_distinct_from_no_archived_stories(self):
        t = parse_timestamp("2026-12-28T14:30Z")
        end = t+390*MIN
        missed = session(t,end,[],[(t,end+MIN)])
        self.assertEqual((missed["covered"],missed["after_close"]),(0,1))
        quiet = session(t,end,[t+i*MIN for i in range(390)],[])
        self.assertEqual((quiet["covered"],quiet["articles"]),(390,0))
        with self.assertRaises(ValueError):
            session(t,end,[],[(t,t-MIN)])
