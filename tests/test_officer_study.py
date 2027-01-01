import unittest
from analysis.officer_study import signals, summarize, n


class OfficerTests(unittest.TestCase):
    def test_cutoff_and_mixed_items(self):
        opens = [n.parse_timestamp("2026-12-23T14:30Z")-i*1440*n.MIN
                 for i in range(6,-1,-1)]
        data = dict(form=["8-K"]*3,items=["5.02","5.02,9.01","2.02,5.02"],
                    acceptanceDateTime=["2026-12-22T13:30Z","2026-12-22T13:31Z",
                                        "2026-12-22T13:32Z"])
        doc = dict(tickers=["ABC"],filings=dict(recent=data))
        self.assertEqual(list(signals(doc,opens)),[("ABC",5),("ABC",6)])
        doc["tickers"].append("XYZ")
        self.assertFalse(list(signals(doc,opens)))

    def test_equal_day_weight(self):
        dates = ["2025-"+str(i) for i in range(7)]
        prices = {s:dict.fromkeys(dates,0) for s in ("SPY","A","B")}
        prices["A"][dates[5]]=6
        prices["SPY"][dates[6]]=1
        prices["B"].pop(dates[1])
        row, = summarize({("A",5),("B",5),("A",6),("B",6)},dates,prices)
        self.assertEqual((row["mean_pp"],row["missing"],row["wins"]),(1,1,1))
