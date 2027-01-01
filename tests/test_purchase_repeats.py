from unittest import TestCase

from analysis.purchase_repeats import compare, unrestricted


class RepeatTests(TestCase):
    def test_separate_repeats_and_equal_sessions(self):
        groups = {"a":["X","X","Y"], "b":["X","Z"]}
        frozen = {"a":["X","Y"],"b":["Z"]}
        def marks(n):
            return {7:n,9:n,11:n,12:1000}
        scores = {"a":{"X":marks(3),"Y":marks(0)},"b":{"X":marks(2),"Z":marks(0)}}
        result = compare(groups,frozen,scores)
        self.assertEqual([result[k]["mean_pp"] for k in ("headline","session","seven_days")],
                         [1.5,1.25,.75])
        del scores["b"]["X"][7]
        with self.assertRaises(ValueError):
            compare(groups,frozen,scores)

    def test_receipt_buffer_and_late_only(self):
        calendar = [dict(date="2026-12-"+d,open="09:30") for d in ("22","23")]
        row = dict(symbol="X",published="2026-12-22T07:00Z",observed="2026-12-22T14:15Z")
        rows = [row,row,dict(row,observed="2026-12-22T14:15:01Z"),
                dict(row,published="2026-12-22T08:15Z")]
        self.assertEqual(unrestricted(rows,calendar),{"2026-12-22":["X","X"],"2026-12-23":["X"]})

    def test_clusters_anchor_at_first_report(self):
        from finance_ai.official_statements import repeated_coverage
        rows = [dict(symbol="X",observed="2026-12-"+day+"T12:00Z",speaker=name,url=str(i))
                for i,(day,name) in enumerate([("01","A"),("01","B"),("07","A"),("08","B")])]
        group, = repeated_coverage(reversed(rows))
        self.assertEqual((group["Headlines"],group["Receipt times"],group["Names as reported"]),
                         (3,2,"A / B"))
