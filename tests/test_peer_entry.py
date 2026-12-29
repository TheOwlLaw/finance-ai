import unittest
from analysis.peer_entry import fresh, measure
from analysis.delayed_news import parse_timestamp, MIN


class Entry(unittest.TestCase):
    def test_previous_scheduled_holding(self):
        p = dict(enumerate(["DBC","SPY","DBC","DBC",None,"DBC","DBC"]))
        self.assertEqual(list(fresh(list(p),p,2)),[0,3,6])

    def test_ask_and_unavailable(self):
        start = parse_timestamp("2026-03-20T13:35Z")
        times = [start,start+375*MIN]
        def quote(t,p):
            return {"t":(t-MIN/60).isoformat(),"bp":p-.01,"ap":p,"bs":1,"as":1}
        raw = [{"DBC":quote(t,p),"SPY":quote(t,500)} for t,p in zip(times,[21,20])]
        self.assertAlmostEqual(measure(times,raw),5)
        raw[1].pop("DBC")
        self.assertEqual(measure(times,raw),"unavailable")
