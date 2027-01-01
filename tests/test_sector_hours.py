from unittest import TestCase
from analysis.sector_hours import sample, summarize


class HoursTests(TestCase):
    def test_score_is_withheld_until_verified(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from shutil import copyfile
        from finance_ai.sector_report import snapshot, PIN, parse_timestamp
        from finance_ai.afternoon_breadth import store
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            call = Path("analysis/sector_event_dec24.json")
            (root/call).parent.mkdir()
            copyfile(Path(__file__).resolve().parents[1]/call, root/call)
            path = root/"research_runs/chip-sector-v1/outcome.json"
            path.parent.mkdir(parents=True)
            bars = {s: [dict(t="2026-12-24T05:00:00Z", o=100, c=c)]
                    for s, c in (("SOXX", 98), ("SPY", 100))}
            store(path, dict(registration=PIN, checked="2026-12-24T18:17:00Z", raw=bars))
            def at(minute):
                return snapshot(root, parse_timestamp(f"2026-12-24T18:{minute}:00Z"))
            self.assertIsNone(at(15)["gap"])
            with self.assertRaises(ValueError):
                at(16)
            self.assertTrue(at(17)["passed"])

    def setUp(self):
        self.days = list(range(22))
        self.calendar = [dict(date=d, open="09:30", close="16:00") for d in self.days]
        self.calendar[-1]["close"] = "13:00"
        self.prices = {s: {d: dict(o=100, c=100) for d in self.days} for s in ("SOXX", "SPY")}

    def test_excludes_unsettled_session(self):
        for d in range(22):
            self.prices["SOXX"][d]["c"] += d
        self.prices["SOXX"][20]["c"] = 200
        self.prices["SOXX"][21]["c"] = 97
        row, = sample(self.days, self.prices, self.calendar)
        self.assertTrue(row["short"])
        self.assertAlmostEqual(row["baseline"], 9.5)
        self.assertAlmostEqual(row["gap"], 3)
        self.assertEqual(summarize([row], row["gap"])["above_fixed"], 0)

    def test_rejects_missing_sessions_and_unrecognized_hours(self):
        with self.assertRaises(ValueError):
            sample(self.days, self.prices, self.calendar[:-1])
        self.calendar[-1]["close"] = "14:00"
        with self.assertRaises(ValueError):
            sample(self.days, self.prices, self.calendar)
