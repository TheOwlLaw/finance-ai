from unittest import TestCase
from analysis.relative_calibration import forecasts, Learner, STEP


class CalibrationTests(TestCase):
    def setUp(self):
        self.days = list(range(170))
        self.bars = {s:{d:dict(o=1,c=1) for d in self.days} for s in ("QQQ","SPY")}
        self.models = [Learner(["QQQ","SPY"]) for _ in range(STEP)]

    def test_no_update_before_completed_block(self):
        self.bars["QQQ"][147]["c"] = 2
        rows = list(forecasts(self.models,self.days,self.bars))
        self.assertTrue(rows[0][1])
        self.assertTrue(all(p == (.5,.5) for p,_ in rows[:21]))
        self.assertGreater(rows[21][0][0],.5)
        self.assertAlmostEqual(rows[21][0][1],(20*.5+7/13)/21)
        self.assertEqual(sum(m.count["QQQ"] for m in self.models),2)

    def test_missing_offset_rejected(self):
        with self.assertRaises(ValueError):
            list(forecasts(self.models[:-1],self.days,self.bars))
