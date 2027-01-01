from itertools import combinations
from statistics import mean
from unittest import TestCase

from finance_ai.dollar_matched import matched, summarize


def row(gap, rising, phase=0, pick='DBC', year='2022'):
    return dict(gap_pp=gap,rising=rising,phase=phase,pick=pick,entry=year+'-01-03')


class MatchedTests(TestCase):
    def test_exact_against_enumeration(self):
        gaps = [-5,2,11,7,-1]
        result = matched([row(g,i in (1,2)) for i,g in enumerate(gaps)])[0]
        expected = mean(sum(pair) for pair in combinations(gaps,2))
        self.assertAlmostEqual(result['expected'],expected)
        self.assertAlmostEqual(result['edge_pp'],(13-expected)/2)

    def test_no_cross_year_asset_or_phase_matching(self):
        groups = matched([row(2,True),row(-10,False,year='2023'),row(-10,False,pick='GLD'),
                          row(-10,False,phase=1)])
        self.assertEqual(groups[0]['edge_pp'],0)
        self.assertEqual(summarize(groups),dict(schedules=0))

    def test_unavoidable_switch_counts_in_denominator(self):
        result = matched([row(4,True),row(0,False),row(20,True,pick='GLD')])[0]
        self.assertEqual(result['informative'],1)
        self.assertEqual(result['switches'],2)
        self.assertEqual(result['edge_pp'],1)
