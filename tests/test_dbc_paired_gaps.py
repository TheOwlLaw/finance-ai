import unittest
from analysis.dbc_paired_gaps import DAY, MIN, spans, explain,parse_timestamp


class PairedGaps(unittest.TestCase):
    def setUp(self):
        self.start = parse_timestamp(DAY+"T18:00Z")
        self.marks = [dict(execution_session=DAY,observed_at=(self.start+i*MIN).isoformat(),
                           strategy_equity=98,control_equity=100) for i in [0,5,9]]
        self.books = {leg:dict(cash=0,positions={s:1}) for leg,s in [("strategy","DBC"),("control","SPY")]}
        self.plan = dict(initial_cash_each_leg=100,max_quote_age_seconds=15,max_spread_bps=15,max_mark_skew_seconds=10)
        self.first,self.last,self.times = next(spans(self.marks))
        self.quotes = [{s:dict(time=(t-MIN/60).isoformat(),bid=v-.01,ask=v+.01)
                        for s,v in [("DBC",price),("SPY",100)]} for t,price in zip(self.times,[98.5,99,98])]

    def row(self):
        return explain(self.first,self.last,self.times,self.quotes,self.books,self.plan)

    def test_only_long_gaps(self):
        self.assertEqual(len(list(spans(self.marks))),1)
        self.assertEqual(self.times[1],self.start+2.5*MIN)

    def test_components(self):
        r = self.row()
        self.assertEqual(r["Status"],"Behind")
        self.assertAlmostEqual(r["Midpoint high"],-.98)
        self.assertAlmostEqual(r["Change from last shown"],r["Feed difference at start"]+r["Move to midpoint"])

    def test_missing(self):
        self.quotes[1] = None
        self.assertEqual(self.row()["Status"],"No pair")
        self.assertNotIn("Midpoint",self.row())

    def test_skew(self):
        self.quotes[1]["SPY"]["time"] = (self.times[1]-MIN/5).isoformat()
        with self.assertRaises(ValueError):
            self.row()

    def test_reverse(self):
        with self.assertRaises(ValueError):
            list(spans(self.marks[::-1]))
