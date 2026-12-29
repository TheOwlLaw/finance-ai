from unittest import TestCase
from analysis.qqq_sessions import state, predict, Learner, NAMES, STEP


class SessionTests(TestCase):
    def setUp(self):
        self.days = list(range(180))
        self.bars = {s:{i:dict(o=100,c=100) for i in self.days} for s in NAMES}

    def test_prior_only_decomposition(self):
        self.bars["QQQ"][63] = dict(o=105,c=99)
        self.bars["QQQ"][64] = dict(o=1,c=1000)
        self.assertEqual(state(self.days,self.bars,64),(True,False))
        self.bars["QQQ"][63] = dict(o=95,c=101)
        self.assertEqual(state(self.days,self.bars,64),(False,True))
        with self.assertRaises(ValueError):
            state(self.days,self.bars,63)

    def test_four_completed_sessions_after_outcome(self):
        models = [Learner(NAMES) for _ in range(STEP)]
        self.bars["QQQ"][147]["c"] = 110
        rows = predict(models,self.days,self.bars)
        for i in range(127,152):
            row = next(rows)
            self.assertEqual(row[0],i)
            self.assertEqual(row[2],(.5,.5,.5))
        row = next(rows)
        self.assertEqual(row[0],152)
        self.assertGreater(row[2][1],.5)
        self.assertEqual(row[2][2],.5)
        self.assertEqual(sum(m.count["QQQ"] for m in models),1)
