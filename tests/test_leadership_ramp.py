from unittest import TestCase
from finance_ai.leadership_ramp import ramp


class RampTests(TestCase):
    def test_cash_waits_and_charges_both_sides(self):
        days = ['a','b']
        bars = {'A':{'a':dict(o=10,c=20),'b':dict(o=20,c=20)}}
        result = ramp(days,bars,dict.fromkeys(days,'A'),2,10)
        self.assertAlmostEqual(result['net'],100*(1.5*.999/1.001-1))
        self.assertEqual(result['trades'],4)

    def test_switch_only_due_sleeve(self):
        days = ['a','b','c']
        bars = {'A':{d:dict(o=1,c=1) for d in days}, 'B':{'c':dict(o=1,c=2)}}
        result = ramp(days,bars,dict(a='A',b='A',c='B'),2,0)
        self.assertAlmostEqual(result['net'],50)
        self.assertEqual(result['trades'],6)

    def test_short_window(self):
        with self.assertRaises(ValueError):
            ramp(['a'],{}, {},2,0)
