from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from finance_ai.event_rejection_counts import audit, summarize, utc_now, isoformat, timedelta


class GateTests(unittest.TestCase):
    def test_multiple_quote_rejections_count_once(self):
        rows = [("News",1,1,"NO_ACTION",'["SPY quote is stale","ABC spread exceeds 35 bps"]'),
                ("News",2,1,"NO_ACTION",'["ABC lacks a valid liquidity snapshot","unknown"]'),
                ("News",3,1,"LONG_CANDIDATE","[]"),("News",3,1,"SHORT_CANDIDATE","[]")]
        result, = summarize(rows)
        self.assertEqual([result[k] for k in ("Events","Directional","Quotes","Quotes only","Other")],
                         [3,1,2,1,1])

    def test_latest_in_window(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"events.sqlite3"
            db = sqlite3.connect(path)
            db.executescript("""
              CREATE TABLE events(id,provider);
              INSERT INTO events VALUES(1,'Sample');
              CREATE TABLE research_theses(event_id,event_version,label,gate_reasons_json,created_at,classifier_version);
            """)
            now = utc_now()
            for version,days,kind in [(1,3,"conservative-rules-v1"),(2,1,"conservative-rules-v2"),
                                      (3,-1,"conservative-rules-v2"),(4,8,"conservative-rules-v2"),(5,0,"other")]:
                db.execute("INSERT INTO research_theses VALUES(1,?,?,?,?,?)",
                           (version,"LONG_CANDIDATE" if version==2 else "NO_ACTION","[]",
                            isoformat(now-timedelta(days=days)),kind))
            db.commit()
            db.close()
            row, = audit(path,now)
            self.assertEqual((row["Events"],row["Directional"]),(1,1))
