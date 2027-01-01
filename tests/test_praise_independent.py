from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis.praise_independent import *
from finance_ai.news_only import initialize


class IndependentTests(TestCase):
    def test_first_batch_and_invalid_timing(self):
        with closing(sqlite3.connect(":memory:")) as db:
            initialize(db)
            for i in range(1,7):
                db.execute("INSERT INTO polls VALUES(?,?,?,?,?,1,1)",
                           (i,"endorsement","2026-12-29T15:00Z","2026-12-29T15:01Z",
                            "error" if i==3 else "ok"))
                db.execute("INSERT INTO headlines VALUES(?,?,?,?,?,?,?)",
                           ("endorsement","https://example.org/"+str(i),"Trump praises Nvidia CEO",
                            "2026-12-29T15:02Z" if i==4 else "2026-12-29T15:00Z",
                            "2026-12-29T14:45Z" if i==6 else "2026-12-29T14:59Z",
                            "gdelt_seen" if i==5 else "rss_date",i))
            rows = list(receipts(db))
            self.assertEqual(len(rows),2)
            event, = events(rows,parse_timestamp("2026-12-29T15:02Z"))
            self.assertEqual(event["receipt"],"2026-12-29T15:01:00+00:00")

    def test_separate_archive_and_lead(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/ARCHIVE).parent.mkdir(parents=True)
            with closing(sqlite3.connect(root/ARCHIVE)) as db:
                initialize(db)
            r = dict(symbol="NVDA",headline="Trump praises Nvidia CEO",url="https://example.org",published="2026-12-29T15:00Z",
                     observed="2026-12-29T15:01Z")
            with patch("analysis.praise_independent.receipts",return_value=[r]), patch(
                 "analysis.praise_independent.review",return_value=[dict(r,observed="2026-12-29T15:05Z")]), patch(
                 "analysis.praise_independent.utc_now",return_value=parse_timestamp("2026-12-29T15:10Z")):
                row, = report(root,None)
                self.assertEqual(row["Entry lead (min)"],4)
                self.assertEqual(row["Status"],"Pending")
                self.assertFalse((root/BASE).exists())

    def test_distinct_stories_or_revisions_never_get_timing_credit(self):
        key = ("url","title","published")
        for other in (("other","title","published"),("url","revised","published"),
                      ("url","title","later")):
            row = {}
            compare(row,{},key,({},other,{}))
            self.assertEqual(row,{"Trader match":"Different report or version"})

    def test_overnight_lead_does_not_advance_the_entry(self):
        event = dict(receipt="2026-12-29T11:00Z",start="2026-12-29T14:35Z")
        other = dict(event,receipt="2026-12-29T11:05Z")
        row = {"Status":"Measured","vs SPY (pp)":1.2,"vs peer (pp)":.2}
        compare(row,event,"same",(other,"same",row.copy()))
        self.assertEqual(row["Receipt lead (min)"],5)
        self.assertEqual(row["Entry lead (min)"],0)
        self.assertEqual(row["Change vs SPY (pp)"],0)
        self.assertEqual(row["Change vs peer (pp)"],0)
