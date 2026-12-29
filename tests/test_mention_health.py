import unittest
from analysis.mention_health import FEEDS, summarize, timedelta, utc_now


class Health(unittest.TestCase):
    def test_overlap_and_boundaries(self):
        now = utc_now()
        start = now-timedelta(days=1)
        records = [(FEEDS[0],"ok",start+timedelta(minutes=m)) for m in (1441,1435,10,10,-10)]
        records.append((FEEDS[0],"error",now))
        a,b = summarize(records,now)
        self.assertEqual(a["Successful"],3)
        self.assertEqual(a["Other results"],1)
        self.assertEqual(a["Recent success (%)"],round(25/14.4,2))
        self.assertEqual(a["Minutes since success"],5)
        self.assertEqual(a["Longest gap (min)"],1425)
        self.assertEqual(b["Recent success (%)"],0)
        self.assertIsNone(b["Minutes since success"])

    def test_continuous(self):
        now = utc_now()
        rows = [(FEEDS[1],"ok",now-timedelta(minutes=m)) for m in range(0,1441,10)]
        self.assertEqual(summarize(rows,now)[1]["Recent success (%)"],100)
