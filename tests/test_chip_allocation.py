from unittest import TestCase
from unittest.mock import patch
from analysis.chip_allocation import NAMES, allocation, evaluate, summary, n


class AllocationTests(TestCase):
    def test_actual_signal_cutoff(self):
        t = n.parse_timestamp("2026-12-29T14:34Z")
        def bars(end):
            return [dict(t=(t+i*n.MIN).isoformat(),o=100 if i<5 else end) for i in range(6)]
        data = {s:bars(99.8) for s in NAMES+["SPY"]}
        data["SPY"] = bars(100)
        data[NAMES[0]] = bars(99.79)
        self.assertEqual(allocation(data,t),1/6)

    def test_keep_original_entry_on_retry(self):
        day = dict(date="2026-12-29",open="09:30",close="16:00")
        first = {"initial":1}
        with patch("analysis.chip_allocation.allocation",return_value=.5), patch.object(
                n,"replay",side_effect=[dict(gap_pp=None),dict(gap_pp=-2)]) as replay, patch.object(
                n,"load",return_value=dict(at=(n.stamp(day,"close")-9*n.MIN).isoformat(),quotes={})):
            row = evaluate(day,{},first,{})
        self.assertEqual(row["delay"],1)
        self.assertEqual(row["weight"],.5)
        self.assertTrue(all(c.args[3]["first"] is first for c in replay.call_args_list))

    def test_constant_exposure_and_shifts(self):
        def row(w,g):
            return dict(weight=w,gap_pp=g,delay=0,rejected={})
        rows = [row(0,-2),row(1,2)]
        r = summary(rows)
        self.assertEqual((r["net"],r["timing"],r["constant"]),(1,1,0))
        self.assertEqual(r["shifts_matching_or_better"],0)
        self.assertNotIn("shifts",summary(rows+[row(1,None)]))
