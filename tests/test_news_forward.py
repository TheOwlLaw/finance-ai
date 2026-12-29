from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, Mock
from finance_ai.tagged_news import initialize_stories
from analysis.news_forward import BASE, archive_path, n, session, summary
from analysis import tagged_outcome as tagged


class NewsForward(TestCase):
    def test_equal_day_mean_and_unscored_exclusion(self):
        def score(date,x):
            return {"Session":date,"Status":"Measured","Pick net vs SPY (pp)":x}
        rows = [score("a",1),score("a",3),score("b",0),{"Status":"Missed"}]
        self.assertEqual(summary(rows),1)
        self.assertIsNone(summary([{"Status":"Pending"}]))

    def test_future_session_survives_restart_without_backfill(self):
        day = dict(date="2027-01-04",open="09:30",close="16:00")
        t = n.stamp(day,"open").astimezone(n.utc_now().tzinfo)+n.MIN
        with TemporaryDirectory() as tmp, patch.object(tagged,"watchlist",return_value={"COST"}), patch.object(
                tagged,"PIN",n.digest(["COST"])):
            root = Path(tmp)
            main = root/"main"
            self.assertEqual(session(root,main,day,t),([],0))
            for p in (main,root/BASE/day["date"]/"collector"):
                p.parent.mkdir(parents=True,exist_ok=True)
                with n.closing(n.sqlite3.connect(archive_path(p))) as db, db:
                    initialize_stories(db)
                    db.execute("CREATE TABLE attempts(status TEXT)")
                    db.execute("INSERT INTO attempts VALUES('ok')")
                    db.execute("INSERT INTO stories(article,version,symbols,created,observed) VALUES('123','a','COST',?,?)",
                               ((t-n.MIN).isoformat(),(t-n.MIN).isoformat()))
            source = Mock(feed="sip")
            broker = Mock()
            now = t+22*n.MIN
            broker.clock.return_value = {"timestamp":now.isoformat()}
            bars = [dict(t=(t+i*n.MIN).isoformat(),o=100) for i in range(6)]
            source.adjusted_minutes_batch.return_value = dict(COST=bars,SPY=bars)
            with patch.object(n,"utc_now",return_value=now):
                rows,count = session(root,main,day,now,(broker,source))
                self.assertEqual(count,1)
                self.assertEqual(rows[0]["Pick"],"SPY")
                again,_ = session(root,main,day,t+51*n.MIN,(broker,source))
                self.assertEqual(rows,again)
                source.adjusted_minutes_batch.assert_called_once()
                (root/BASE/day["date"]/n.ROOT/"remaining"/"COST.json").unlink()
                missed,_ = session(root,main,day,t+51*n.MIN,(broker,source))
                self.assertEqual(missed[0]["Status"],"Missed")
                source.adjusted_minutes_batch.assert_called_once()
