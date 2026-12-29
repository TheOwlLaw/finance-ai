from datetime import timedelta
from hashlib import sha256
from unittest import TestCase

from analysis.world_news_overlap import START, STEP, compare


def sample(slot, standard, hour):
    def hashes(names):
        return [sha256(name.encode()).hexdigest() for name in names]
    stamp = (START + slot * STEP).isoformat()
    return dict(slot=slot, anchor=stamp, end=stamp, query="q",
                hits=dict(standard=hashes(standard), hour=hashes(hour)))


class OverlapTests(TestCase):
    def test_fixed_followup_and_first_detection(self):
        records = [sample(1, ["late", "new"], []),
                   sample(0, ["old news", "same"], ["same", "late", "missing"]),
                   dict(sample(2, ["excluded"], []), error="timeout")]
        events = [(name, (START + timedelta(minutes=m)).isoformat()) for name, m in
                  [("OLD  news", 1), ("old news", -1), ("same", 0), ("missing", -1441),
                   ("late", 15), ("missing", 16), ("new", 23)]]
        early = compare(records[:2], events, START + 2*STEP)["first_detection"]
        self.assertEqual(early["standard"]["pending"], 1)
        result = compare(records, events, START + 3*STEP)
        self.assertEqual(result["valid_pairs"], 2)
        groups = result["first_detection"]
        self.assertEqual(groups["hour"], dict(already_recorded=0, later_within_15m=1,
                                               pending=0, unmatched_after_15m=1))
        self.assertEqual(groups["both"]["already_recorded"], 1)
        self.assertEqual(groups["standard"]["already_recorded"], 1)
        self.assertEqual(groups["standard"]["later_within_15m"], 1)
        self.assertEqual(sum(sum(row.values()) for row in groups.values()), 5)
