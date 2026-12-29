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
                      returns=dict(DRI=.03,SPY=.01,XLY=.005),stress_excess=dict(SPY=.01,WGO=-.01,XLY=.02))
        with patch.object(report, "revision", return_value=result), \
                patch.object(report.dal_report, "snapshot", return_value=dict(ready=5,completed=4)), \
                patch.object(report.cluster_report, "snapshot", side_effect=ValueError):
            a,b,c = report.table(None,None)
        self.assertEqual(a["vs SPY"], "+2.00 pp")
        self.assertEqual(a["Peer ETF"], "XLY")
        self.assertEqual(a["Pick vs peer"], "+2.500 pp")
        self.assertEqual(a["Peer vs SPY"], "-0.500 pp")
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

    def test_quote_failures_withhold_only_affected_group(self):
        from tempfile import TemporaryDirectory
        from shutil import copyfile
        from finance_ai.afternoon_breadth import load, store
        from finance_ai.strategy_experiment import digest
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = Path("analysis/revision_pair_registration.json")
            (root/"analysis").mkdir()
            copyfile(path,root/path)
            out = root/"research_runs/filing-quotes-v2"
            out.mkdir(parents=True)
            clean = dict(failed=[],excess_bp={"SPY":12})
            bad = dict(failed=[["entry","WGO",211]],excess_bp={"SPY":15})
            store(out/"complete.json",dict(calendar=digest(load(path)["calendar"]),feed="sip",
                  status="complete",comparison=dict(JETS=clean,IWM=clean,XLY=bad)))
            stage,rows = report.quote_summary(root)
            self.assertEqual(stage,"complete")
            self.assertEqual(rows[0]["Ask to bid vs SPY"],"-")
            self.assertEqual(rows[1]["Ask to bid vs SPY"],"+12.00 bp")


class AttributionTests(TestCase):
    def test_no_pre_entry_gap_and_original_share_basis(self):
        bars = {1:dict(o=100,c=120), 2:dict(o=90,c=95)}
        parts = report.dal_report.session_parts([1,2],bars,10)
        self.assertAlmostEqual(parts[0],.25*9990/10010)
        self.assertAlmostEqual(parts[1],-.30*9990/10010)
        self.assertEqual(report.dal_report.session_parts([2],bars,10)[1],0)

    def test_equal_weight_and_reconciliation(self):
        parts = dict(CLNE=(.02,-.03),FMAO=(.04,.01),SPY=(.01,0))
        data = dict(ready=5, completed=5, total=5, through="2026-12-28",
                    returns=dict(SPY=.01),stress_excess=dict(SPY=-.02),
                    session_parts=parts,basket=.02)
        with patch.object(report,"revision",side_effect=ValueError), \
             patch.object(report.dal_report,"snapshot",side_effect=ValueError), \
             patch.object(report.cluster_report,"snapshot",return_value=data):
            row = report.table(None,None)[2]
            self.assertEqual(row["Market hours"],"+2.000 pp")
            self.assertEqual(row["Overnight"],"-1.000 pp")
            data["basket"] = .03
            self.assertEqual(report.table(None,None)[2]["Status"],"Unverified")
