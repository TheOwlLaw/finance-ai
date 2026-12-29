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
