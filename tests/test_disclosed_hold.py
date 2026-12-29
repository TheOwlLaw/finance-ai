from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch,Mock
from analysis import disclosed_hold as h


class HoldTests(TestCase):
    def quotes(self,t):
        return {s:dict(t=(t-h.timedelta(seconds=1)).isoformat(),bp=100,ap=100,
                       bs=1,**{"as":1}) for s in h.q.NAMES+["SPY"]}

    def test_replay_and_first_session_pin(self):
        days = [dict(date=d,open="09:30",close="16:00") for d in h.DATES]
        broker = Mock()
        broker.calendar.return_value = days
        raw = dict(first=self.quotes(h.q.ENTRY),last=self.quotes(h.q.END))
        with TemporaryDirectory() as folder, patch.object(h.q,"utc_now",return_value=h.DUE), patch.object(
                h.q,"report",return_value=dict(status="measured")), patch.object(
                h.q,"clients",return_value=(broker,Mock(feed="sip"))), patch.object(
                h.q,"checked_time",return_value=h.DUE), patch.object(
                h.q,"latest",side_effect=lambda m,t,n:self.quotes(t)) as latest:
            root = h.Path(folder)
            h.q.publish(root/h.q.OUT,dict(raw=raw))
            result = h.forward(root,True)
            self.assertEqual(result,h.forward(root))
            self.assertEqual(latest.call_count,8)
            fee = .999/1.001
            self.assertAlmostEqual(result["hold"],100*(fee-1))
            self.assertAlmostEqual(result["daily"],100*(fee**5-1))
            self.assertAlmostEqual(result["matched"],0)
            self.assertAlmostEqual(result["saved"],result["hold"]-result["daily"])
            raw["first"].pop("SPY")
            with patch.object(h.q,"load",side_effect=[dict(raw=raw),h.q.load(root/h.OUT)]):
                with self.assertRaises(ValueError):
                    h.forward(root)

    def test_waits_for_quotes(self):
        with patch.object(h.q,"utc_now",return_value=h.DUE-h.timedelta(seconds=1)):
            self.assertEqual(h.forward(None,True)["status"],"pending")
