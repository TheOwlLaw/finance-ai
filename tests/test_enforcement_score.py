from unittest import TestCase
from analysis.enforcement_score import combine


def result(day=29,symbol="GOOGL",gap=-1,time="14:35",status="Measured"):
    return {"Entry":f"2026-12-{day}T{time}Z","Stock":symbol,"Peer":"XLC","Status":status,
            "vs SPY (pp)":gap,"vs peer (pp)":gap}


class EnforcementTests(TestCase):
    def test_no_replacement_of_failed_earliest_quote(self):
        rows,stats=combine({"SEC":[result(time="15:30")],"FTC":[result(status="Quote checks failed")],
                            "White House":[dict(result(),Sample="Historical")]})
        self.assertEqual(rows[0]["Reports"],2)
        self.assertEqual(rows[0]["Source"],"FTC")
        self.assertIsNone(stats)

    def test_ties_and_equal_session_weight(self):
        rows,stats=combine({"SEC":[result(),result(symbol="META")],"FTC":[result(gap=3)],
                            "White House":[dict(result(day=30,gap=0),Sample="Forward")]})
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0]["Source"],"SEC")
        self.assertEqual(stats["hit"],50)
        self.assertEqual(stats["spy"],-.5)

    def test_exclude_earlier_history_and_invalid_returns(self):
        feeds={"SEC":[result(day=28)],"FTC":[],"White House":[]}
        self.assertEqual(combine(feeds),([],None))
        feeds["SEC"].append(result(gap=float("nan")))
        with self.assertRaises(ValueError):
            combine(feeds)
