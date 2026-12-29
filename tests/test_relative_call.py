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

    def test_panel_requires_every_fund_and_uses_original_exit(self):
        from analysis.relative_call import panel_snapshot, registered_call
        from datetime import timedelta
        days = registration()["calendar"][1:23]
        probs = registered_call()["probabilities"]
        now = due(days[-1])
        raw = {s:[dict(t=d+"T05:00:00Z",o=100,h=110,l=90,
                       c=102 if i==20 and s=="DBC" else 100)
                  for i,d in enumerate(days)] for s in ["SPY",*probs]}
        record = dict(plan=dict(id="cross-market-shadow-v1"),result=dict(day=days[-1]),
                      observed=now.isoformat(),next_open=(now+timedelta(days=1)).isoformat(),
                      days=days,bars=raw)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(panel_snapshot(root, due(days[19]))["status"],"pending")
            self.assertEqual(panel_snapshot(root,now)["status"],"awaiting prices")
            path = root/"research_runs/cross-market-shadow-v1"/(days[-1]+".json")
            publish(path, record)
            result = panel_snapshot(root,now)
            self.assertEqual(len(result["gaps"]),7)
            self.assertAlmostEqual(result["gaps"]["DBC"],2*9990/10010)
            self.assertAlmostEqual(result["losses"][0],sum((p[0]-(s=="DBC"))**2 for s,p in probs.items())/7)
        with TemporaryDirectory() as tmp:
            raw["EEM"].pop(1)
            publish(Path(tmp)/"research_runs/cross-market-shadow-v1"/path.name,record)
            with self.assertRaises(ValueError):
                panel_snapshot(Path(tmp),now)

    def test_interim_curve_cannot_score_forecast(self):
        from analysis.relative_call import panel_snapshot,registered_call
        from datetime import timedelta
        call = registered_call()
        days = call["days"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            def save(n):
                day = days[n-1]
                now = due(day)
                raw = {s:[dict(t=d+"T05:00:00Z",o=100,h=110,l=90,
                               c=103 if s=="QQQ" else 100) for d in days[:n]]
                       for s in ["SPY",*call["probabilities"]]}
                publish(root/"research_runs/cross-market-shadow-v1"/(day+".json"),
                        dict(plan=dict(id="cross-market-shadow-v1"),result=dict(day=day),
                             observed=now.isoformat(),next_open=(now+timedelta(days=1)).isoformat(),
                             days=days[:n],bars=raw))
            save(2)
            self.assertEqual(panel_snapshot(root,due(days[0]),progress=True)["status"],"pending")
            self.assertEqual(panel_snapshot(root,due(days[1]))["status"],"pending")
            interim = panel_snapshot(root,due(days[-1]),progress=True)
            self.assertEqual(interim["status"],"interim")
            self.assertEqual(len(interim["curve"]),2)
            self.assertNotIn("gaps",interim)
            self.assertNotIn("losses",interim)
            save(21)
            final = panel_snapshot(root,due(days[-1]),progress=True)
            self.assertEqual(final["status"],"scored")
            last = final["curve"][-1]
            self.assertAlmostEqual(last["QQQ"]-last["SPY"],final["gaps"]["QQQ"])
