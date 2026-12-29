from unittest import TestCase
from datetime import timedelta
from analysis.settlement_quotes import START, STOP, selected, parse_timestamp


class SettlementStudy(TestCase):
    def test_first_per_session_no_recap_drift(self):
        item = dict(observed=START,published=START,agency="FTC",dollars=100,symbol="GOOGL",sources=["a"])
        later = dict(item,observed=START+timedelta(minutes=1),sources=["b"])
        event, = selected([later,item],STOP,False)
        self.assertEqual(parse_timestamp(event["start"]),parse_timestamp("2026-12-29T14:35Z"))
        item["sources"].append("c")
        self.assertEqual(list(selected([item],STOP,False)),[event])
        self.assertFalse(list(selected([item],STOP,True)))

    def test_screen_and_rollover(self):
        t = parse_timestamp("2026-12-31T21:00Z")
        r = dict(observed=t,published=t,agency="SEC",dollars=100,symbol="MSFT",sources=["a"])
        event, = selected([r],STOP,False)
        self.assertEqual(parse_timestamp(event["start"]),parse_timestamp("2027-01-04T14:35Z"))
        self.assertFalse(list(selected([r],START,False)))
        self.assertFalse(list(selected([dict(r,published=START-timedelta(seconds=1))],STOP,False)))
        self.assertFalse(list(selected([dict(r,observed=STOP)],STOP,False)))

    def test_agency_date_only_for_verified_recap(self):
        from analysis.settlement_timing import RECAP, comparison
        from tempfile import TemporaryDirectory
        from pathlib import Path
        t = parse_timestamp("2026-12-17T21:27:45.136391Z")
        r = dict(observed=t,published=t,agency="FTC",dollars=1000000000,symbol="GOOGL",sources=[RECAP])
        with TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertFalse(comparison(root,[dict(r,sources=["other"])],STOP))
            self.assertFalse(comparison(root,[dict(r,agency="SEC")],STOP))
            self.assertFalse(comparison(root,[r],t-timedelta(seconds=1)))
            a,b = comparison(root,[r],STOP)
            self.assertLess(parse_timestamp(a["Entry"]),t)
            self.assertGreater(parse_timestamp(b["Entry"]),t)
            self.assertEqual(a["Status"],"Awaiting quotes")
