from unittest import TestCase
from analysis.dbc_entry_delay import DELAYS,calculate


class Delay(TestCase):
    def setUp(self):
        self.ok = {"SPY":"pass","DBC":"pass"}
        self.end = {s:dict(bid=99) for s in self.ok}
        self.samples = {d:({"SPY":dict(ask=100 if d==0 else 99),"DBC":dict(ask=99)},self.ok.copy()) for d in DELAYS}

    def test_decomposition(self):
        first,second,*_ = calculate(self.samples,self.end,self.ok)
        self.assertEqual(first["Waiting effect (pp)"],0)
        self.assertEqual(second["Same entry vs SPY (pp)"],0)
        self.assertAlmostEqual(second["Waiting effect (pp)"],.999/1.001)
        self.assertAlmostEqual(second["Vs original SPY (pp)"],first["Vs original SPY (pp)"])
        self.assertLess(second["DBC (%)"],0)

    def test_missing_entry(self):
        self.samples[10][1]["DBC"]="spread"
        rows = calculate(self.samples,self.end,self.ok)
        self.assertEqual(rows[1]["Status"],"Unpaired")
        self.assertNotIn("DBC (%)",rows[1])

    def test_missing_reference(self):
        self.samples[0][1]["SPY"]="benchmark"
        with self.assertRaises(ValueError):
            calculate(self.samples,self.end,self.ok)

    def test_missing_exit(self):
        with self.assertRaises(ValueError):
            calculate(self.samples,self.end,dict(self.ok,DBC="skew"))
