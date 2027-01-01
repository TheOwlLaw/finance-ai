from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from datetime import timedelta
from analysis import disclosed_outcome as q


class InitialReports(TestCase):
    def test_no_early_prices_and_first_capture_replays(self):
        with TemporaryDirectory() as folder, patch.object(q,"verify"), patch.object(q,"utc_now") as now, patch.object(q,"clients") as clients, patch.object(q,"latest") as fetch, patch.object(q,"checked_time",return_value=q.DUE):
            root = Path(folder)
            now.return_value = q.ENTRY
            self.assertEqual(q.report(root,True)["status"],"pending")
            clients.assert_not_called()
            now.return_value = q.DUE
            clients.return_value = None,None
            def quotes(market,t,names):
                return {s:dict(t=(t-timedelta(seconds=1)).isoformat(),bp=100,ap=100,bs=1,**{"as":1})
                        for s in ["SPY",names[0]]}
            fetch.side_effect = quotes
            result = q.report(root,True)
            self.assertEqual(result["entered"],1)
            self.assertAlmostEqual(result["gap_pp"],100*(.999/1.001-1)/12)
            self.assertEqual(q.report(root),result)
            self.assertEqual(fetch.call_count,2)
            with patch.object(q,"NAMES",["OTHER"]),self.assertRaises(ValueError):
                q.report(root)

    def test_wrong_snapshot(self):
        with patch.object(q,"load",return_value={"hits":[]}),self.assertRaises(ValueError):
            q.verify(Path.cwd())
