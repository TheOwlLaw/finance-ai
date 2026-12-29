from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from analysis.commodity_replay import audit, replay, cf


class ReplayTests(TestCase):
    def test_switch_overnight_and_cash(self):
        days = list(range(46))
        bars = {s:{d:dict(o=50+d+i,c=51+d*1.1+i) for d in days}
                for i,s in enumerate(("DBC","SPY"))}
        calls = [dict(rotation="DBC" if d<21 else None,
                      confirmed="DBC" if d in (1,24) else "SPY") for d in days]
        reference = cf.score(days,bars,calls)
        for fee in (10,30):
            for key,value in replay(days,bars,calls,fee).items():
                self.assertAlmostEqual(value,reference[str(fee)][key],places=12)

    def test_ui_no_network_or_writes(self):
        with TemporaryDirectory() as d, patch.object(cf,"clients") as clients:
            rows = audit(Path(d))
            self.assertEqual(rows[0]["prices"],"unchecked")
            clients.assert_not_called()
            self.assertFalse(list(Path(d).iterdir()))
