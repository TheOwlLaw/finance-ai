from unittest import TestCase
from unittest.mock import patch
from analysis.dbc_midday_replay import predict
from analysis.dbc_midday_cost import measure


class MiddayReplay(TestCase):
    def test_future_and_same_day_returns_excluded(self):
        block = [("2024-01-02",.1,.2),("2025-01-02",.2,.3),
                 ("2026-01-02",.3,-5),("2026-01-03",.4,-5)]
        self.assertEqual(predict([block,block],"2026-01-02",.5),"DBC")
        self.assertEqual(predict([block,block],"2026-01-03",.5),"Abstain")
        self.assertEqual(predict([block,block],"2026-01-02",-.5),"Abstain")

    def test_no_credit_for_abstaining(self):
        for x,expected in [(None,"Missing"),(0,"Flat"),(.4,"Abstain")]:
            pick = predict([[],[]],"2026-02-01",x)
            self.assertEqual(pick,expected)
            self.assertIsNone(measure(({},pick,x,100)))

    def test_missing_entry_cannot_earn_cash_return(self):
        day = dict(date="2026-04-01",open="09:30",close="16:00")
        from analysis.dbc_midday_cost import digest
        call = (day,"DBC",.1,None)
        with patch("analysis.dbc_midday_cost.load",return_value=dict(pin=digest(call),raw=dict(first={},last={}))):
            self.assertEqual(measure(call)["status"],"unpriced")
