import unittest
from analysis.statement_companies import symbols


class Mentions(unittest.TestCase):
    def test_multiple(self):
        self.assertEqual(symbols("HPE and Hewlett Packard Enterprise partner with Eli Lilly"),["HPE","LLY"])

    def test_boundaries(self):
        self.assertEqual(symbols("Kioni Holdings reports news - Bank of America"),[])
        self.assertEqual(symbols("hpe IBMx TSMC2"),[])
        self.assertEqual(symbols("NI Holdings CEO resigns - Publisher"),["NODK"])

    def test_possessive(self):
        self.assertEqual(symbols("bank of america's CEO comments on rates"),["BAC"])
