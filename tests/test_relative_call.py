from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis.forecast_watch import publish
from analysis.relative_call import snapshot
from analysis.trio_forward import PIN, TRIO, registration, due


class ForwardTest(TestCase):
    def test_exact_horizon_even_after_missed_close(self):
        days = registration()["calendar"][:23]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(snapshot(root,due(days[20]))["status"],"pending")
            self.assertEqual(snapshot(root,due(days[21]))["status"],"awaiting prices")
            raw = {s:[dict(t=d+"T05:00:00Z",o=95 if i==0 else 100,h=110,l=90,
                           c=105 if i==21 and s=="QQQ" else 100)
                      for i,d in enumerate(days)] for s in TRIO}
            publish(root/"research_runs/trio-forward"/(days[-1]+".json"),
                    dict(pin=PIN,through=days[-1],checked=due(days[-1]).isoformat(),raw=raw))
            result = snapshot(root,due(days[-1]))
            self.assertAlmostEqual(result["gap"],5*9990/10010)
            self.assertAlmostEqual(result["losses"][0],(1-result["probabilities"][0])**2)
