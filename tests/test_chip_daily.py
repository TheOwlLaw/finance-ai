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
            for _ in range(2):
                self.assertEqual(c.cycle(root,days,market)["pending"],1)
            fetch.assert_called_once()
            clock.return_value = c.parse_timestamp("2026-12-30T21:15Z")
            self.assertEqual(c.cycle(root,days,market)["pending"],1)
            clock.return_value += timedelta(minutes=1)
            self.assertEqual(c.cycle(root,days,market)["headline"],[1,1])
            self.assertEqual(c.cycle(root,days)["headline"],[1,1])
            self.assertEqual(market.daily_bars_batch.call_count,2)
            self.assertEqual(c.cycle(root/"empty",days,market)["missed"],1)
