from datetime import datetime, timezone
from unittest import TestCase
from analysis.dbc_volume import balance, volumes


class VolumeTest(TestCase):
    def test_direction_and_weight_can_disagree(self):
        days = list(range(22))
        prices = {d:{"c":100+min(d,12)-max(0,d-12)} for d in days}
        volume = {d:1 if d<=12 else 2 for d in days}
        volume[0] = 9999
        self.assertEqual(balance(days,prices,volume),(3,-.2))
        with self.assertRaises(ValueError):
            balance(days[1:],prices,volume)
        with self.assertRaises(ValueError):
            balance(days,prices,dict.fromkeys(days,0))

    def test_calendar(self):
        t = datetime(2026,12,29,1,tzinfo=timezone.utc)
        days = ["2026-12-28"]
        self.assertEqual(volumes([(t,7)],days),{days[0]:7})
        for rows in ([],[(t,1),(t,2)],[(t,-1)]):
            with self.assertRaises(ValueError):
                volumes(rows,days)

    def test_disjoint_dates_are_fixed_before_removing_winner(self):
        from analysis.dbc_volume_cases import diagnostic
        rows = [dict(entry=i,end=i+20,gap=g) for i,g in [(21,-2),(20,99),(0,4)]]
        result = diagnostic(rows)
        self.assertEqual(result["wins"],1)
        self.assertEqual(result["mean"],1)
        self.assertEqual(result["without_best"],-2)
        self.assertEqual(result["sensitivity"]["n"],2)

    def test_entry_close_and_volume_do_not_change_votes(self):
        from analysis.dbc_volume_cases import cases
        from unittest.mock import patch
        days = [f"2026-{i:03}" for i in range(43)]
        bars = {s:{d:dict(o=100,c=150-i) for i,d in enumerate(days)} for s in ("DBC","SPY")}
        vols = dict.fromkeys(days,1)
        bars["SPY"][days[-1]]["c"] = 110
        with patch("analysis.dbc_volume_cases.calls",return_value={days[22]:("DBC",False)}):
            def run():
                row, = cases(days,bars,vols,dict(lookback=21))
                return row
            before = run()
            bars["DBC"][days[22]]["c"] = 500
            vols[days[22]] = 1000000
            self.assertEqual(run(),before)
            self.assertEqual(before["votes"],(True,True))
            self.assertAlmostEqual(before["gap"],2*.999/1.001)
