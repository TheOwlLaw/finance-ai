from unittest import TestCase
from analysis.selector_entry import starts, gaps, reprice, required


class SelectorEntryTests(TestCase):
    def test_rotations_include_both_sides_and_skip_unchanged_holds(self):
        plan = dict(a=("DBC",False),b=("DBC",False),c=("QQQ",False),d=(None,False))
        initial = {"a":{"SPY","QQQ","DBC"}}
        self.assertEqual(required(plan,False),initial)
        self.assertEqual(required(plan,True),{**initial,"c":{"DBC","QQQ"},"d":{"QQQ"}})

    def test_latest_disjoint_dates_and_warmup(self):
        self.assertEqual(starts(272+62),[])
        self.assertEqual(starts(272+63),[272])
        self.assertEqual(starts(272+2*63+5),[277,340])

    def test_only_entry_changes_and_identical_legs_stay_tied(self):
        bars = {s:{"a":dict(o=100,c=101),"b":dict(o=102,c=110)} for s in ("QQQ","SPY")}
        schedule = {"a":("QQQ",False)}
        self.assertEqual(gaps(["a","b"],bars,schedule,10),[0,0])
        revised = reprice(bars,{"a":{"QQQ":{5:1.01},"SPY":{5:1}}},5)
        spy,qqq = gaps(["a","b"],revised,schedule,10)
        self.assertAlmostEqual(spy,100*(110/101-110/100)*.999/1.001)
        self.assertEqual(qqq,0)
        self.assertEqual(bars["QQQ"]["a"]["o"],100)
        self.assertEqual(revised["QQQ"]["b"],bars["QQQ"]["b"])
