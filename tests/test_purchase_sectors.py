from datetime import timedelta
from unittest import TestCase

from analysis.purchase_sectors import components, peer, stamp, OFFSETS


class PurchaseSectorTests(TestCase):
    def test_pre_entry_only_and_missing_history(self):
        days = list(range(6))
        prices = {s:{i:{"c":v} for i,v in enumerate(series)} for s,series in {
            "SPY":[100]*6, "A":[100,101,99,102,1,500],
            "B":[100,101,99,102,500,1],"C":[100,99,101,98,1,500]}.items()}
        self.assertEqual(peer(days,prices,4,"A",3,["B","C"])[0],"B")
        self.assertIsNone(peer(days,prices,4,"A",3,["C"])[0])
        del prices["A"][1]
        self.assertEqual(peer(days,prices,4,"A",3,["B"]),(None,"short history"))

    def test_fees_only_on_stocks_and_shared_peer(self):
        day = dict(date="2026-12-17",open="09:30")
        prices = {s:{day["date"]:{"c":v}} for s,v in
                  {"SPY":101,"A":104,"B":102,"C":99,"F":103}.items()}
        minutes = {s:[dict(t=(stamp(day,"open")+timedelta(minutes=i)).isoformat(),o=100)
                      for i in OFFSETS] for s in prices}
        result = components(day,["A","B","C"],minutes,prices,{"A":"F","B":"F","C":None})
        self.assertAlmostEqual(result["A"][1],2)
        self.assertAlmostEqual(result["B"][2],102*.999/1.001-103)
        self.assertEqual(result["C"][1],0)
        for total,fund,residual in result.values():
            self.assertAlmostEqual(total,fund+residual)
        minutes["F"].pop()
        with self.assertRaises(KeyError):
            components(day,["A"],minutes,prices,{"A":"F"})
