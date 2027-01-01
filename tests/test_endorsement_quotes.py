from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis import endorsement_quotes as eq


def row(time="2026-12-29T14:00Z"):
    return dict(symbol="NVDA",observed=time,published=time,url="https://example.org/story",
                headline="Trump praises NVIDIA stock",source="trader")


class EndorsementQuotes(TestCase):
    def test_first_receipt_and_post_close(self):
        now = eq.parse_timestamp("2026-12-29T22:00Z")
        calls = list(eq.candidates([row("2026-12-29T14:02Z"),row(),row("2026-12-29T21:01Z")],now))
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[0][0]["peer"],"SMH")
        self.assertEqual(eq.parse_timestamp(calls[0][0]["start"]),eq.parse_timestamp("2026-12-29T14:35Z"))
        self.assertEqual(calls[1][0]["start"][:10],"2026-12-30")

    def test_timing_and_unmapped(self):
        now = eq.parse_timestamp("2026-12-29T15:00Z")
        rows = [dict(row(),published="2026-12-29T13:44Z"),row("2026-12-29T15:01Z"),
                row("2026-12-29T09:00Z"),dict(row(),symbol="UNKNOWN")]
        self.assertFalse(list(eq.candidates(rows,now)))

    @patch("analysis.endorsement_quotes.receipts",return_value=[row()])
    @patch("analysis.endorsement_quotes.utc_now")
    def test_freeze_before_entry_and_skip_missed(self,clock,receipts):
        with TemporaryDirectory() as tmp:
            root = eq.Path(tmp)
            clock.return_value = eq.parse_timestamp("2026-12-29T14:35Z")
            self.assertEqual(eq.report(root,None,True)["missed"],1)
            self.assertFalse((root/eq.BASE).exists())
            clock.return_value = eq.parse_timestamp("2026-12-29T14:30Z")
            self.assertEqual(eq.report(root,None,True)["rows"][0]["Status"],"Pending")
            earlier = row("2026-12-29T13:59Z")
            receipts.return_value = [earlier,row()]
            with patch.object(eq,"measure") as measure:
                self.assertEqual(eq.report(root,None,True)["conflicts"],1)
                self.assertEqual(measure.call_args.args[1][0]["identity"],eq.digest(row()))
            receipts.return_value = [earlier]
            with self.assertRaises(ValueError):
                eq.report(root,None)
            receipts.return_value = []
            with self.assertRaises(ValueError):
                eq.report(root,None)
