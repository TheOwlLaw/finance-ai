import unittest
from unittest import TestCase
from analysis.tagged_outcome import OPEN, MIN, pair, select, replay


class PairedNews(TestCase):
    def test_match_first_only_and_no_late_entry(self):
        def row(i,article="1",version="same"):
            return article,version,"ABC",OPEN.isoformat(),(OPEN+i*MIN).isoformat()
        def pick(*rows):
            return select(rows,{"ABC"})
        a = pick(row(5,"2"),row(0))
        self.assertEqual(pair(a,pick(row(15)))["ABC"]["minute"],(OPEN+MIN).isoformat())
        self.assertFalse(pair(a,pick(row(16))))
        self.assertFalse(pair(a,pick(row(3,"2"),row(6))))
        self.assertFalse(pair(a,pick(row(1,version="revision"))))

    def test_pair_is_scored_on_separate_clocks(self):
        t = OPEN+MIN
        u = t+MIN
        def bars(start):
            return {s:[dict(t=(start+i*MIN).isoformat(),o=100) for i in range(37)]
                    for s in ("ABC","SPY")}
        a,b = bars(t),bars(u)
        a["ABC"][5]["o"] = 101
        b["ABC"][5]["o"] = 99
        for raw in (a,b):
            raw["ABC"][36]["o"] = 102
        pairs = {"ABC":dict(minute=t.isoformat(),trader=u.isoformat())}
        raw = {t.isoformat():a,u.isoformat():b}
        self.assertAlmostEqual(replay(pairs,raw)[0]["difference"],4)
        pairs["ABC"]["minute"] = u.isoformat()
        self.assertEqual(replay(pairs,raw)[0]["difference"],0)
        b["SPY"].pop()
        with self.assertRaises(ValueError):
            replay(pairs,raw)

    def test_no_early_capture_and_reproducible_result(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from analysis import tagged_outcome as study
        t = (OPEN+MIN).isoformat()
        pairs = {"ABC":dict(minute=t,trader=t,identity="test")}
        with TemporaryDirectory() as tmp, patch.object(study,"utc_now") as now, patch.object(
                study,"selection",return_value=pairs) as selection, patch.object(study,"clients") as clients:
            root = Path(tmp)
            now.return_value = study.DUE-MIN
            self.assertEqual(study.report(root,None,True)["status"],"pending")
            selection.assert_not_called()
            now.return_value = study.DUE
            broker,market = Mock(),Mock()
            broker.clock.return_value = dict(timestamp=study.DUE.isoformat())
            market.feed = "sip"
            clients.return_value = broker,market
            market.adjusted_minutes_batch.return_value = {
                s:[dict(t=(OPEN+(i+1)*MIN).isoformat(),o=100) for i in range(37)] for s in ("ABC","SPY")}
            self.assertEqual(study.report(root,None,True)["mean_pp"],0)
            self.assertEqual(study.report(root,None)["status"],"scored")
            market.adjusted_minutes_batch.assert_called_once()
            selection.return_value = {}
            with self.assertRaises(ValueError):
                study.report(root,None)

    def test_earlier_is_not_always_the_minute_collector(self):
        from analysis.tagged_outcome import timing
        a,b = OPEN.isoformat(), (OPEN+MIN).isoformat()
        pairs = {s:dict(minute=x,trader=y) for s,x,y in
                 [("A",a,b),("B",b,a),("C",b,b)]}
        rows = [dict(symbol=s,minute=x,trader=y) for s,x,y in
                [("A",-1,-3),("B",-5,-2),("C",8,8)]]
        self.assertEqual(timing(pairs,rows),dict(minute_first=1,trader_first=1,
                         ties=1,earlier_pp=-1.5,later_pp=-4))
        self.assertIsNone(timing(pairs,rows[2:])["earlier_pp"])
        self.assertIsNone(timing({},[])["later_pp"])

class PartialCoverage(unittest.TestCase):
    def test_incomplete_pair_excluded_without_filling_price(self):
        from analysis.tagged_outcome import partition
        t = (OPEN+MIN).isoformat()
        pairs = {s:dict(minute=t,trader=t) for s in ("ABC","DEF")}
        bars = [dict(t=(OPEN+(i+1)*MIN).isoformat(),o=100) for i in range(37)]
        raw = {t:dict(ABC=bars,DEF=bars[:-1],SPY=bars)}
        rows,gaps = partition(pairs,raw)
        self.assertEqual([r["symbol"] for r in rows],["ABC"])
        self.assertEqual(gaps["DEF"],[["minute","DEF",1],["trader","DEF",1]])
        raw[t]["DEF"] = bars+[bars[-1]]
        with self.assertRaises(ValueError):
            partition(pairs,raw)
