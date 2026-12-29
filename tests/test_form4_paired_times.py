from unittest import TestCase
from datetime import timedelta
from analysis.form4_paired_times import compare,stamp


class PairedTimes(TestCase):
    def test_three_pairs_require_same_dates_and_fractional_asset(self):
        prior,days,quotes = {},{},{}
        def pair(t,valid):
            q = dict(time=(t-timedelta(seconds=1)).isoformat(),bid=99.99,ask=100)
            return dict(SPY=q,ABC=q if valid else dict(error="missing"))
        for i,date in enumerate(("17","18","21","22","24")):
            d = "2026-12-"+date
            session = prior[d] = dict(date=d,open="09:30",close="13:00" if i==4 else "16:00")
            a,b = stamp(session,"open"),stamp(session,"close")
            days[d] = dict(Entry=pair(a+timedelta(minutes=5),False),
                           Exit=pair(b-timedelta(seconds=5),i<3))
            quotes[d] = [pair(a+timedelta(hours=1),i<3),pair(b-timedelta(minutes=10),i>=2)]
        asset = dict(symbol="ABC",tradable=True,fractionable=True)
        data = dict(ABC=dict(asset=asset,days=days))
        result = compare(prior,data,quotes)
        self.assertEqual(result["original"],0)
        self.assertEqual(result["later_entry"],3)
        self.assertEqual(result["later_entry_qualified"],1)
        self.assertEqual(result["both"],1)
        self.assertEqual(result["both_qualified"],0)
        asset["fractionable"] = False
        self.assertEqual(compare(prior,data,quotes)["later_entry_qualified"],0)
