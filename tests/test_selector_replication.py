from unittest import TestCase
from analysis.selector_replication import blocks


class ReplicationTests(TestCase):
    def test_no_discovery_outcomes_reused(self):
        paths = [(list(range(i,i+63)), {i:("QQQ",False),i+21:("DBC",False),i+42:("SPY",False)})
                 for i in (0,63,126)]
        groups = list(blocks(paths))
        self.assertEqual(groups,[(83,84,104,"DBC"),(104,105,125,"SPY"),
                                 (146,147,167,"DBC"),(167,168,188,"SPY")])
        days = [d for _,start,end,_ in groups for d in range(start,end+1)]
        self.assertEqual(len(set(days)),84)
        self.assertFalse(set(days).intersection(range(126,147)))

    def test_reject_overlap(self):
        trial = (list(range(63)),{21:("SPY",False),42:("QQQ",False)})
        with self.assertRaises(ValueError):
            list(blocks([trial,trial,trial]))
