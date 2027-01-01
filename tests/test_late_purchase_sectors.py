from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, Mock

from analysis import late_purchase_sectors as t


class ForwardPeers(TestCase):
    def setUp(self):
        self.day = dict(date="2026-12-30",open="09:30",close="16:00")
        self.open = t.study.stamp(self.day,"open")
        self.names = ["A","B"]
        self.days = [(self.open-timedelta(days=i)).date().isoformat() for i in range(22,0,-1)]
        self.raw = {s:[dict(t=d+"T05:00Z", o=100,c=100 if s=="SPY" else 100+i%3)
                       for i,d in enumerate(self.days)] for s in t.FUNDS+["A","SPY"]}
        self.raw["B"] = []

    def test_history_only(self):
        history = dict(days=self.days,raw=self.raw)
        picks = t.assign(self.day["date"],self.names,history)
        self.assertIn(picks["A"],t.FUNDS)
        self.assertIsNone(picks["B"])
        self.raw["A"].append(dict(t="2026-12-30T05:00Z",o=100,c=104))
        with self.assertRaises(ValueError):
            t.assign(self.day["date"],self.names,history)

    def test_no_backfill_and_frozen_choice(self):
        with TemporaryDirectory() as temp, patch.object(t,"utc_now") as clock, patch.object(
                t.study,"clients") as clients, patch.object(t.study,"checked_time") as checked:
            root = Path(temp)
            folder = root/"research_runs/late-purchases-v1"
            call = dict(records={"A":"x","B":"y"},checked=(self.open-timedelta(hours=2)).isoformat())
            t.study.publish(folder/"2026-12-30.call.json",call)
            clock.return_value = self.open
            self.assertEqual(t.check(root,self.day,"pending",True)["status"],"missed before open")
            clients.assert_not_called()
            broker, market = Mock(),Mock(feed="sip")
            broker.calendar.return_value = [dict(date=d) for d in self.days]
            market.daily_bars_batch.return_value = self.raw
            clients.return_value = broker,market
            clock.return_value = checked.return_value = self.open-timedelta(hours=1)
            locked = t.check(root,self.day,"pending",True)
            clock.return_value = self.open
            self.assertEqual(t.check(root,self.day,"pending",False),locked)
            market.daily_bars_batch.assert_called_once()

    def test_reconcile_and_reject_mismatched_time(self):
        def data(values):
            return dict(daily={s:[dict(t="2026-12-30T05:00Z",o=100,c=v)] for s,v in values.items()},
                        minutes={s:[dict(t="2026-12-30T14:37Z",o=100)] for s in values})
        raw = data(dict(A=104,B=102,SPY=101))
        saved = dict(raw=raw,gap_pp=t.study.score(self.day,self.names,raw))
        funds = data(dict(XLK=103))
        result = t.attribution(self.day,dict(A="XLK",B=None),saved,funds)
        self.assertAlmostEqual(result["sector_pp"],1.)
        self.assertAlmostEqual(result["residual_pp"],saved["gap_pp"]-1)
        funds["minutes"]["XLK"][0]["t"]="2026-12-30T14:38Z"
        with self.assertRaises(ValueError):
            t.attribution(self.day,dict(A="XLK",B=None),saved,funds)
