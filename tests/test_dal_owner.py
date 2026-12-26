from pathlib import Path
from unittest import TestCase

from analysis.dal_owner import PIN, score, load, digest


class OwnerTest(TestCase):
    def test_pin(self):
        item = load(Path("analysis/dal_owner_registration.json"))
        self.assertEqual(digest(item), PIN)
        self.assertFalse(item["plan"]["orders"])
        self.assertEqual(len(item["calendar"]), 5)

    def test_compare_both(self):
        prices = {s: {"a": {"o": 100}, "b": {"c": c}}
                  for s, c in (("DAL", 101), ("JETS", 102), ("SPY", 100))}
        result = score(["a", "b"], prices, 10)
        self.assertAlmostEqual(result["excess"]["SPY"], .01 * 9990 / 10010)
        self.assertLess(result["excess"]["JETS"], 0)
        self.assertLess(result["stress_excess"]["SPY"], result["excess"]["SPY"])

class SnapshotTest(TestCase):
    def test_partial_missing_and_tampered(self):
        import json
        from tempfile import TemporaryDirectory
        from shutil import copyfile
        from finance_ai.dal_report import NAME, snapshot, parse_timestamp
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "analysis").mkdir()
            path = Path("analysis/dal_owner_registration.json")
            copyfile(path, root / path)
            folder = root / "research_runs" / NAME
            folder.mkdir(parents=True)
            now = parse_timestamp("2026-12-23T02:00:00Z")
            self.assertEqual(snapshot(root, now)["ready"], 2)
            self.assertEqual(snapshot(root, now)["completed"], 0)
            raw = {s: [dict(t="2026-12-21T05:00:00Z", o=10, c=close)]
                   for s, close in (("SPY", 10), ("DAL", 11), ("JETS", 12))}
            evidence = dict(raw=raw, registration=PIN, sha=digest(raw), checked="2026-12-21T22:00:00Z")
            out = folder / "2026-12-21.json"
            out.write_text(json.dumps(evidence))
            result = snapshot(root, now)
            self.assertEqual(result["completed"], 1)
            self.assertLess(result["excess"]["JETS"], 0)
            self.assertGreater(result["excess"]["SPY"], 0)
            raw["DAL"][0]["c"] = 21
            out.write_text(json.dumps(evidence))
            with self.assertRaises(ValueError):
                snapshot(root, now)
