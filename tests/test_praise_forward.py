from unittest import TestCase
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from analysis.praise_forward import *


class Forward(TestCase):
    def test_cutoffs_and_duplicates(self):
        row = dict(symbol="NVDA",published=START.isoformat(),observed=START.isoformat(),url="b")
        rows = [row,dict(row,url="a"),dict(row,symbol="AMD",observed=(START+timedelta(minutes=16)).isoformat()),
                dict(row,symbol="META",published=(START-timedelta(seconds=1)).isoformat())]
        event, = events(rows,START+timedelta(hours=1))
        self.assertEqual(event["identity"],digest(rows[1]))
        self.assertEqual(event["peer"],"SMH")
        self.assertEqual(parse_timestamp(event["start"]),parse_timestamp("2026-12-29T14:35Z"))

    @patch("analysis.praise_forward.review")
    @patch("analysis.praise_forward.utc_now")
    @patch("analysis.praise_forward.clients")
    @patch("analysis.praise_forward.boundary")
    def test_replay(self,bound,connect,clock,review):
        review.return_value = [dict(symbol="NVDA",published=START.isoformat(),observed=START.isoformat(),url="a")]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            clock.return_value = START
            self.assertEqual(report(root,None,True)[0]["Status"],"Pending")
            connect.assert_not_called()
            clock.return_value = parse_timestamp("2026-12-29T21:16Z")
            broker,market = Mock(),Mock()
            market.feed = "sip"
            connect.return_value = broker,market
            broker.clock.return_value = dict(timestamp=clock.return_value.isoformat())
            broker.calendar.return_value = CAL[:1]
            bound.side_effect = [{s:dict(ask=100) for s in ("SPY","NVDA","SMH")},
                                 {s:dict(bid=100 if s=="SPY" else 101) for s in ("SPY","NVDA","SMH")}]
            row, = report(root,None,True)
            self.assertEqual(row,report(root,None)[0])
            self.assertEqual(row["vs peer (pp)"],0)
            self.assertGreater(row["vs SPY (pp)"],0)
            connect.assert_called_once()
