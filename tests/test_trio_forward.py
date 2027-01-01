from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from analysis.trio_forward import snapshot, registration, validate, due, PIN, TRIO
from analysis.forecast_watch import publish


class TrioForward(TestCase):
    def setUp(self):
        self.plan = registration()
        self.days = self.plan["calendar"]

    def record(self,n):
        dates = self.days[:n]
        raw = {s:[dict(t=d+"T05:00:00Z",o=100,h=110,l=100,c=109 if s=="GLD" else 100)
                  for d in dates] for s in TRIO}
        return dict(pin=PIN,through=dates[-1],checked=due(dates[-1]).isoformat(),raw=raw)

    def test_pending_stale_and_final(self):
        with TemporaryDirectory() as tmp, patch("analysis.trio_forward.clients") as broker:
            root = Path(tmp)
            self.assertEqual(snapshot(root,due("2026-12-27"),publish)["status"],"pending")
            folder = root/"research_runs/trio-forward"
            publish(folder/(self.days[0]+".json"),self.record(1))
            self.assertIsNone(snapshot(root,due(self.days[0]),publish)["beat"])
            self.assertEqual(snapshot(root,due(self.days[1]))["status"],"stale")
            publish(folder/(self.days[-1]+".json"),self.record(63))
            result = snapshot(root,due(self.days[-1]),publish)
            self.assertTrue(result["beat"])
            self.assertAlmostEqual(result["contributions_pp"]["GLD"],result["gap_pp"])
            self.assertAlmostEqual(result["contributions_pp"]["QQQ"],0)
            self.assertAlmostEqual(result["gap_pp"],3*.999/1.001)
            broker.assert_not_called()

    def test_bad_dates_and_missing_prices(self):
        row = self.record(2)
        with self.assertRaises(ValueError):
            validate(row,self.plan,due(self.days[0]))
        with self.assertRaises(ValueError):
            validate(row,self.plan,due(self.days[1]),self.days[0])
        row["raw"]["GLD"].pop()
        with self.assertRaises(ValueError):
            validate(row,self.plan,due(self.days[1]))
