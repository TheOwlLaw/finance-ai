from unittest import TestCase
from analysis.praise_coverage import coverage, START, WINDOW


class SearchCoverage(TestCase):
    def test_overlap_excludes_errors_and_future(self):
        t = START
        polls = [(t+WINDOW,"ok"),(t+WINDOW,"ok"),(t+2*WINDOW,"error"),(t+4*WINDOW,"ok")]
        r = coverage(polls,[(t,t+2*WINDOW)],t,t+5*WINDOW,t+3*WINDOW)
        self.assertEqual(r["percent"],50)
        self.assertEqual(r["other"],1)
        self.assertEqual(r["sleep_overlap"],15)
        self.assertEqual(r["longest_minutes"],15)

    def test_cutoff_and_no_checks(self):
        t = START
        self.assertIsNone(coverage([],None,t,t+3*WINDOW,t+WINDOW))
        r = coverage([(t+3*WINDOW,"ok")],None,t,t+3*WINDOW,t+4*WINDOW)
        self.assertEqual(r["percent"],0)
        self.assertIsNone(r["sleep_overlap"])
        self.assertEqual(r["missed_minutes"],30)

    def test_partial_last_window(self):
        r = coverage([(START+WINDOW*1.5,"ok")],[],START,START+4*WINDOW,START+2*WINDOW)
        self.assertEqual(r["percent"],50)
        self.assertEqual(r["missed_minutes"],7.5)
