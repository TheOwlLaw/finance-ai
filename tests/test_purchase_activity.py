from datetime import timedelta
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from analysis.purchase_activity import START, HOUR, activity, audit, schedule


class PurchaseActivity(TestCase):
    def test_edges_and_future(self):
        end = START + 3*HOUR
        runs = [(START-HOUR,START+HOUR,"ok",3),
                (START+HOUR,START+2*HOUR,"ok",3),
                (START,START+HOUR,"error",0)]
        stats = activity(START,end,START+HOUR,runs)
        self.assertEqual((stats["successful"],stats["failed"]), (0,1))
        self.assertEqual(stats["longest_gap_min"],60)
        self.assertEqual(activity(START,end,end,runs)["longest_gap_min"],120)
        self.assertIsNone(activity(START,end,START,runs)["longest_gap_min"])

    def test_empty_responses_and_gap(self):
        runs = [(START,START+HOUR,"ok",0)]
        end = START + 2*HOUR
        self.assertIn("no records",activity(START,end,end,runs)["activity"])
        runs.append((START+HOUR, end,"ok",1))
        self.assertEqual(activity(START,end,end,runs)["activity"],"No gap over 1 hour")
        later = end+HOUR+timedelta(seconds=1)
        self.assertIn("Search gap",activity(START,later,later,runs)["activity"])

    @patch("analysis.purchase_activity.searches",return_value=[])
    def test_first_six_hours_and_weekend(self, searches):
        root = Path(__file__).resolve().parents[1]
        rows = [dict(session=d["date"],status="empty") for d,c in schedule(root) if c>START]
        results = audit(root,None,rows,START+24*HOUR)
        self.assertEqual(results[0]["longest_gap_min"],13*60)
        self.assertEqual(results[0]["study"],"Empty with limited coverage")
        self.assertEqual(results[3]["from_utc"],results[2]["until_utc"])
        self.assertEqual(rows[0]["status"],"empty")
