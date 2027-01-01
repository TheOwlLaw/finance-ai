from unittest import TestCase
from analysis.leader_session_years import timing, choose, blocks


class YearTests(TestCase):
    def test_recenter_after_omission(self):
        rows = [("2023","GLD",True,5),("2024","GLD",False,1),
                ("2025","GLD",True,9),("2024","DBC",True,100)]
        self.assertEqual(timing(rows,"GLD"),4)
        self.assertEqual(timing(rows,"GLD","2025"),2)
        self.assertEqual(timing(rows,"GLD","2024"),0)

    def test_no_outcome_from_selection_year_needed(self):
        days = [f"2022-{i:03}" for i in range(63)]
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("GLD","SPY")}
        picks = {d:("GLD",i<21) for i,d in enumerate(days)}
        for d in days[21:42]:
            bars["GLD"][d]["o"] = 90
        # Future prices and signals deliberately absent.
        future = [f"2023-{i:03}" for i in range(63)]
        self.assertEqual(choose(days+future,bars,picks,"2023",bars),"GLD")
        self.assertIsNone(choose(days,bars,picks,"2022",bars))

    def test_partial_block_excluded(self):
        self.assertEqual(blocks(["2024"]*21,{}, {},1),([],[]))
