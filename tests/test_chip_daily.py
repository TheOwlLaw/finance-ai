from datetime import date,timedelta,datetime,timezone
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch
from analysis import chip_daily as c


class DailyChipTests(TestCase):
    def test_empty_stale_and_invalid(self):
        r = dict(observed="2026-12-30T14:00Z",query=c.QUERY,scanned=0,review=[])
        self.assertEqual(c.bucket(r),"unusable")
        r.update(scanned=1,review=[dict(title="Trump chip export restrictions - Wire",published="bad")])
        self.assertEqual(c.bucket(r),"unusable")
        r["review"][0]["published"] = "Wed, 30 Dec 2026 06:00:00 GMT"
        self.assertEqual(c.bucket(r),"no hit")

    @patch("analysis.chip_daily.utc_now")
    @patch("analysis.chip_daily.fetch")
    def test_freeze_and_delay(self,fetch,clock):
        days = [dict(date=str(date(2026,12,10)+timedelta(days=i)),open="09:30",close="16:00") for i in range(21)]
        def bars(ds,move):
            return {s:[dict(t=d["date"]+"T15:00Z",o=100,c=100+(move if s=="SOXX" else 0))
                       for d in ds] for s in c.SYMBOLS}
        market = Mock(feed="sip")
        market.daily_bars_batch.side_effect = [bars(days[:-1],1),bars(days[-1:],2)]
        clock.return_value = c.parse_timestamp("2026-12-30T14:00Z")
        fetch.return_value = dict(observed=clock.return_value.isoformat(),query=c.QUERY,scanned=1,
              review=[dict(title="Trump chip export restrictions - Wire",published="Wed, 30 Dec 2026 13:55:00 GMT")])
        with TemporaryDirectory() as tmp:
            root = c.Path(tmp)
            c.publish(root/c.ROOT/"calendar.json",days)
            for _ in range(2):
                self.assertEqual(c.cycle(root,days,market)["pending"],1)
            fetch.assert_called_once()
            from analysis.chip_rotation import report
            path = root/c.ROOT/"2026-12-30.json"
            self.assertEqual(c.load(path)["targets"],["SPY","SOXX"])
            self.assertEqual(report(root,market)["pending"],1)
            market._get.assert_not_called()
            clock.return_value = c.parse_timestamp("2026-12-30T21:15Z")
            self.assertEqual(c.cycle(root,days,market)["pending"],1)
            clock.return_value += timedelta(minutes=1)
            self.assertEqual(c.cycle(root,days,market)["headline"],[1,1])
            self.assertEqual(c.cycle(root,days)["headline"],[1,1])
            self.assertEqual(market.daily_bars_batch.call_count,2)
            market._get.side_effect = [dict(quotes=[dict(t="2026-12-30T"+t+"Z",bp=99.99,ap=100,
                                                        bs=1,**{"as":1})])
                                       for t in ("14:34:59","20:59:54") for _ in range(2)]
            data = report(root,market)
            self.assertEqual(data["results"]["changed"],1)
            self.assertEqual(data,report(root))
            self.assertEqual(market._get.call_count,4)
            self.assertEqual(c.cycle(root/"empty",days,market)["missed"],1)
