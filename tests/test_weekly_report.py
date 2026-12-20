from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from finance_ai import weekly_report as report


class WeeklyTests(TestCase):
    def test_before_first_close(self):
        rows = report.table(Path("."), report.dal_report.parse_timestamp("2026-12-21T14:00:00Z"))
        self.assertEqual([r["Status"] for r in rows], ["Pending"]*3)

    def test_stress_and_stale(self):
        result = dict(ready=5, completed=5, total=5, through="2026-12-28",
                      returns=dict(DRI=.03,SPY=.01),stress_excess=dict(SPY=.01,WGO=-.01,XLY=.02))
        with patch.object(report, "revision", return_value=result), \
                patch.object(report.dal_report, "snapshot", return_value=dict(ready=5,completed=4)), \
                patch.object(report.cluster_report, "snapshot", side_effect=ValueError):
            a,b,c = report.table(None,None)
        self.assertEqual(a["vs SPY"], "+2.00 pp")
        self.assertEqual(a["Worst stressed gap"], "-1.00 pp vs WGO")
        self.assertEqual(a["Status"], "Did not beat all under stress")
        self.assertEqual(b["Status"], "Missing prices")
        self.assertEqual(c["Status"], "Unverified")

    def test_disagreement(self):
        common = dict(ready=1,completed=1,total=5,through="2026-12-21",stress_excess=dict(SPY=.01))
        with patch.object(report,"revision",return_value=dict(common,returns=dict(DRI=.03,SPY=.01))), \
                patch.object(report.dal_report,"snapshot",return_value=dict(common,returns=dict(DAL=.02,SPY=.02))), \
                patch.object(report.cluster_report,"snapshot",return_value=dict(ready=0,completed=0)):
            with self.assertRaisesRegex(ValueError,"benchmark"):
                report.table(None,None)
