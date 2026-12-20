from unittest import TestCase
from analysis.owner_clusters import clusters, score, parse_timestamp


class ClusterTests(TestCase):
    now = parse_timestamp("2026-12-20T03:00:00Z")

    def row(self, key, owner, day="2026-12-17", direct=True):
        tx = dict(day=day, direct=direct, security="Common Stock", shares="100", price="10")
        result = dict(symbol="ABC", owner=owner, insider=True, sales=False, plan=False, purchases=[tx])
        return key, 1, dict(result=result, checked="2026-12-19T03:00:00Z",
                            accepted="2026-12-18T21:00:00Z")

    def test_two_buyers(self):
        rows = [self.row("a", "01"), self.row("b", "2")]
        found = clusters(rows, {"ABC": {1}}, self.now)
        self.assertEqual(found["ABC"]["2026-12-17"]["owners"], 2)
        self.assertFalse(clusters(rows, {"ABC": {1, 2}}, self.now))

    def test_exclusions(self):
        first = self.row("a", "001")
        for other in [self.row("b", "1"), self.row("c", "2", "2026-12-16"),
                      self.row("d", "2", direct=False), self.row("e", None)]:
            self.assertFalse(clusters([first, other], {"ABC": {1}}, self.now))
        with self.assertRaises(ValueError):
            clusters([first, first], {"ABC": {1}}, self.now)
        with self.assertRaises(ValueError):
            clusters([first], {"ABC": {1}}, parse_timestamp("2026-12-18T22:00:00Z"))

    def test_separate_benchmarks(self):
        prices = {s: {"a": {"o": 100}, "b": {"c": c}}
                  for s, c in (("ABC", 105), ("DEF", 97), ("SPY", 100), ("IWM", 102))}
        result = score(["a", "b"], prices, 10)
        self.assertAlmostEqual(result["excess"]["SPY"], .01 * 9990 / 10010)
        self.assertLess(result["excess"]["IWM"], 0)
        self.assertLess(result["stress_excess"]["SPY"], 0)

    def test_registration(self):
        from analysis.owner_clusters import PIN, digest, load, Path
        reg = load(Path("analysis/owner_clusters_registration.json"))
        self.assertEqual(digest(reg), PIN)
        self.assertIs(reg["plan"]["orders"], False)
        self.assertEqual(set(reg["plan"]["issuers"]), {"FMAO", "CLNE"})
        self.assertEqual(reg["plan"]["issuers"]["CLNE"]["2026-12-18"]["owners"], 3)

    def test_dashboard_early_close_and_mixed_result(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        import shutil
        from finance_ai.cluster_report import snapshot, NAME, PIN
        from finance_ai.strategy_experiment import digest
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "analysis").mkdir()
            shutil.copy("analysis/owner_clusters_registration.json", root / "analysis")
            folder = root / "research_runs" / NAME
            folder.mkdir(parents=True)
            dates = ["21", "22", "23", "24"]
            raw = {s: [dict(t=f"2026-12-{day}T05:00:00Z", o=100, c=close) for day in dates]
                   for s, close in (("CLNE", 106), ("FMAO", 96), ("SPY", 100), ("IWM", 102))}
            archive = dict(raw=raw, sha=digest(raw), registration=PIN, checked="2026-12-24T18:16:00Z")
            path = folder / "2026-12-24.json"
            path.write_text(json.dumps(archive))
            before = snapshot(root, parse_timestamp("2026-12-24T18:15:59Z"))
            self.assertEqual(before["completed"], 0)
            result = snapshot(root, parse_timestamp(archive["checked"]))
            self.assertEqual(result["completed"], 4)
            self.assertGreater(result["excess"]["SPY"], 0)
            self.assertLess(result["excess"]["IWM"], 0)
            archive["registration"] = "other"
            path.write_text(json.dumps(archive))
            with self.assertRaises(ValueError):
                snapshot(root, parse_timestamp(archive["checked"]))
