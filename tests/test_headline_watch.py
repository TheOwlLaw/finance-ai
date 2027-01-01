import sqlite3
from unittest import TestCase
from analysis.headline_watch import record, scan, parse_timestamp


class MentionTests(TestCase):
    def test_tags_and_names(self):
        names = {"DIS","NVDA"}
        rows = [dict(symbols=tags,headline="Disney and Nvidia, not Disneyland")
                for tags in (["MS"],["DIS"])]
        self.assertEqual(list(scan(rows,names)),[("DIS","outside"),("NVDA","outside"),
                         ("DIS","direct"),("NVDA","other_watchlist")])
        self.assertFalse(list(scan([dict(symbols=[],headline="Disneyland")],names)))

    def test_revisions_and_clock(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        now = parse_timestamp("2026-12-29T10:15Z")
        row = dict(id=1,symbols=["MS"],headline="Disney",created_at="2026-12-29T10:00Z",
                   updated_at="2026-12-29T10:01Z")
        rows = [row,dict(row,id=2,updated_at="2026-12-29T10:16Z"),
                dict(row,id=3,created_at="2026-12-29T09:59Z")]
        self.assertEqual(record(db,rows,{"DIS"},now),(3,0))
        self.assertEqual(record(db,[dict(row,symbols=["DIS"])],{"DIS"},
                         parse_timestamp("2026-12-29T10:16Z")),(1,1))
        self.assertEqual(db.execute("SELECT id,category FROM mentions JOIN first_seen USING(id) WHERE timely").fetchall(),
                         [("1","outside")])
