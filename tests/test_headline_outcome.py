from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis.headline_outcome import *
from analysis.headline_watch import record


class Outcomes(TestCase):
    def test_selection(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        at = OPEN.isoformat()
        row = dict(id=1,headline="Disney",symbols=["MS"],created_at=at,updated_at=at)
        record(db,[row,dict(row,id=2),dict(row,id=3,headline="Disney Nvidia"),
                   dict(row,id=4,symbols=["DIS"]),dict(row,id=5,symbols=["NVDA"])],
               {"DIS","NVDA"},OPEN)
        self.assertEqual([x["article"] for x in select(db)],["1","4"])
        late = END-37*MIN
        record(db,[dict(row,id=6,headline="Nvidia",created_at=late.isoformat(),
                        updated_at=late.isoformat())],{"NVDA"},late)
        self.assertEqual(len(select(db)),2)

    @patch("analysis.headline_outcome.clients")
    @patch("analysis.headline_outcome.utc_now")
    def test_archive(self,clock,connect):
        from unittest.mock import Mock
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/FILE).parent.mkdir(parents=True)
            with closing(sqlite3.connect(root/FILE)) as db, db:
                record(db,[dict(id=1,headline="Disney",symbols=[],created_at=OPEN.isoformat(),
                           updated_at=OPEN.isoformat())],{"DIS"},OPEN)
            clock.return_value = DUE-MIN
            self.assertEqual(report(root,True)["status"],"pending")
            connect.assert_not_called()
            clock.return_value = DUE
            broker,market = Mock(),Mock()
            connect.return_value = broker,market
            broker.clock.return_value = dict(timestamp=DUE.isoformat())
            market.feed = "sip"
            raw = {s:[dict(t=(OPEN+(i+1)*MIN).isoformat(),o=100) for i in range(37)]
                   for s in ("DIS","SPY")}
            raw["DIS"][5]["o"] = 99
            raw["DIS"][36]["o"] = 98
            market.adjusted_minutes_batch.return_value = raw
            last = raw["DIS"].pop()
            with self.assertRaises(ValueError):
                report(root,True)
            self.assertFalse((root/OUTPUT).exists())
            raw["DIS"].append(last)
            result = report(root,True)
            self.assertEqual(result,report(root))
            self.assertEqual(result["summary"][0]["Mean signed gap (pp)"],2.)
            self.assertIsNone(result["summary"][1]["Mean signed gap (pp)"])
    def test_partial_after_retry_window(self):
        t = OPEN+MIN
        items = [dict(start=t.isoformat(),symbol=s,group="direct") for s in ("DIS","NVDA")]
        series = {s:[dict(t=(t+i*MIN).isoformat(),o=100) for i in range(37)]
                  for s in ("SPY","DIS","NVDA")}
        raw = {t.isoformat():series}
        series["DIS"].pop(7)
        with self.assertRaises(ValueError):
            evaluate(items,raw,FINAL-MIN)
        rows = evaluate(items,raw,FINAL)
        self.assertEqual(rows[0]["missing_minutes"],{"DIS":1})
        self.assertIsNone(rows[0]["signed_pp"])
        self.assertEqual(rows[1]["signed_pp"],0.)
        series["SPY"].pop(1)
        self.assertTrue(all(r["signed_pp"] is None for r in evaluate(items,raw,FINAL)))
        series["DIS"][1] = series["DIS"][0]
        with self.assertRaises(ValueError):
            evaluate(items,raw,FINAL)
