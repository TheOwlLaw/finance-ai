from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from analysis import selector_forward as sf


class SelectorForward(TestCase):
    def test_closed_deadline_cannot_backfill(self):
        inputs = sf.inputs(Path.cwd())
        with TemporaryDirectory() as folder, patch.object(sf,"inputs",return_value=inputs), patch.object(sf,"clients") as api:
            rows = sf.check(Path(folder),sf.parse_timestamp("2026-12-29T14:30Z"),True)
            self.assertEqual([r["status"] for r in rows],["missed","pending","pending"])
            api.assert_not_called()

    def test_replay_and_result_binding(self):
        dates,strategy = sf.inputs(Path.cwd())
        def bars(days):
            return {s:[dict(t=d+"T05:00:00Z",o=100,h=110,l=90,c=105 if s=="QQQ" else 100)
                       for d in days] for s in strategy["symbols"]}
        start = dates[399]
        call = dict(target="QQQ",momentum="DBC",counts={"QQQ":21},rule="QQQ")
        with TemporaryDirectory() as folder, patch.object(sf,"inputs",return_value=(dates,strategy)), patch.object(sf,"forecast",return_value=call):
            root = Path(folder)
            path = root/sf.ROOT/(start+".json")
            record = dict(start=start,checked="2026-12-29T12:45Z",raw=bars(dates[:399]),call=call)
            sf.publish(path,record)
            now = sf.due(dates[419])
            self.assertEqual(sf.check(root,now)[0]["status"],"awaiting prices")
            sf.publish(path.with_suffix(".result.json"),dict(source=sf.digest(record),checked=now.isoformat(),raw=bars(dates[399:420])))
            row = sf.check(root,now)[0]
            self.assertAlmostEqual(row["vs_spy"],5*.999/1.001)
            self.assertEqual(row["vs_qqq"],0)
            with self.assertRaises(ValueError):
                sf.check(root,now-sf.timedelta(seconds=1))

class ContinuousTests(TestCase):
    def setUp(self):
        self.days = list(range(63))
        self.bars = {s:{i:dict(o=100,c=100) for i in self.days} for s in ("SPY","QQQ","DBC")}
        self.rows = [dict(start=i,end=i+20,status="scored",target="QQQ",momentum="DBC")
                     for i in (0,21,42)]

    def test_no_turnover_on_repeat(self):
        books = sf.continuous(self.days,self.bars,self.rows)
        self.assertEqual(books["Selector"]["trades"],2)
        self.assertEqual(books["QQQ"],books["Selector"])
        self.assertAlmostEqual(books["SPY"]["net"],.999/1.001-1)

    def test_overnight_move_belongs_to_outgoing_position(self):
        self.bars["QQQ"][21]["o"] = 110
        self.rows[1]["target"] = "DBC"
        self.rows[2]["target"] = None
        result = sf.continuous(self.days,self.bars,self.rows)["Selector"]
        self.assertEqual(result["trades"],4)
        self.assertAlmostEqual(result["net"],1.1*(.999/1.001)**2-1)

    def test_missed_window_blocks_combination(self):
        self.rows[1]["status"] = "missed"
        with self.assertRaises(ValueError):
            sf.continuous(self.days,self.bars,self.rows)
