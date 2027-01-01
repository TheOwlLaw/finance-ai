from unittest import TestCase
from analysis.filing_overlap import join


class FilingOverlapTests(TestCase):
    def test_shared_issuer_and_reused_symbol(self):
        events = {"a": dict(ciks=["001", "2", "1"], items=["4.02", "9.01"]),
                  "b": dict(ciks=["1"], items=["5.02"])}
        result = dict(symbol="ABC", purchases=[{}, {}])
        matches = join(events, [("x", 1, result), ("y", 2, result), ("z", 3, result)])
        self.assertEqual(matches["x"], ("ABC", 2, [("a", ["4.02", "9.01"]), ("b", ["5.02"])]))
        self.assertEqual(matches["y"][2], [("a", ["4.02", "9.01"])])
        self.assertEqual(matches["z"][2], [])

    def test_duplicate_accession(self):
        row = ("x", 1, dict(symbol="ABC", purchases=[]))
        with self.assertRaises(ValueError):
            join({}, [row, row])

    def test_economic_matches_require_separate_reports_and_same_issuer(self):
        from analysis.filing_overlap import possible_duplicates
        tx = dict(day="2026-12-24", security="Ordinary Shares", shares="3000", price="2.94")
        def report(key, issuer, **changes):
            purchase = dict(tx, **changes)
            return key, issuer, dict(purchases=[purchase, purchase])
        rows = [report("a", 1), report("b", 1, security="ordinary  shares", price="2.940"),
                report("c", 2), report("d", 1, day="2026-12-23"),
                report("e", 1, security="Class C"), report("f", 1, shares="3001"),
                report("g", 1, price="2.95")]
        self.assertEqual(list(possible_duplicates(rows).values()), [["a", "b"]])
