from unittest import TestCase
from unittest.mock import patch
from finance_ai.afternoon_breadth import SECTORS, FUNDS, LIMITS, predict, validate, at, score, MissingQuote


class AfternoonTests(TestCase):
    def setUp(self):
        self.day = '2026-12-17'
        first = dict.fromkeys(SECTORS+['SPY'],100)
        last = dict(first)
        last.update(dict.fromkeys(SECTORS[:5],101))
        self.call = dict(day=self.day,observed=at(self.day,'12:20').isoformat(),
                         first=first,last=last,prediction=predict(first,last),
                         rule=[SECTORS,6,'13:00','15:50',LIMITS])

    def test_majority_and_ties(self):
        self.assertEqual(self.call['prediction'],dict(leaders=5,target='QQQ'))
        self.call['last'][SECTORS[5]] = 101
        self.assertEqual(predict(self.call['first'],self.call['last'])['target'],'RSP')
        with self.assertRaises(ValueError):
            validate(self.call,self.day)

    def test_late(self):
        with self.assertRaises(ValueError):
            validate(dict(self.call,observed=at(self.day,'12:45').isoformat()),self.day)

    @patch('finance_ai.afternoon_breadth.boundary')
    def test_wait_then_score(self, boundary):
        self.assertIsNone(score(self.call,None,at(self.day,'16:05')))
        boundary.assert_not_called()
        boundary.side_effect = [{s:dict(ask=100) for s in FUNDS},
                                {s:dict(bid=p) for s,p in zip(FUNDS,[101,102,103])}]
        result = score(self.call,None,at(self.day,'16:06'))
        self.assertAlmostEqual(result['gap'],.02)
        self.assertEqual([c.args[1].hour for c in boundary.call_args_list],[13,15])

    @patch('finance_ai.afternoon_breadth.boundary',side_effect=MissingQuote('wide'))
    def test_no_return_when_missing(self, boundary):
        result = score(self.call,None,at(self.day,'16:06'))
        self.assertEqual(result['status'],'unavailable')
        self.assertNotIn('gap',result)
