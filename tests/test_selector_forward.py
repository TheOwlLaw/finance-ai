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
