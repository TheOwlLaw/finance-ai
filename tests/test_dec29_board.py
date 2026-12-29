from unittest import TestCase
from datetime import timedelta
from analysis.dec29_board import describe,parse_timestamp


class Afternoon(TestCase):
    due = parse_timestamp("2026-12-29T21:06Z")

    def test_pending(self):
        for mins,expected in [(-1,"Waiting for prices"),(0,"Prices due"),(5,"Prices overdue")]:
            self.assertEqual(describe("named_purchases",dict(status="pending"),
                            self.due+timedelta(minutes=mins),self.due),(expected,None))

    def test_late_entry(self):
        row = dict(status="pending",due="2026-12-29T19:31Z")
        self.assertEqual(describe("named_purchases",row,self.due,self.due),("Prices overdue",None))

    def test_not_losses(self):
        for key,row,status in [("dbc_midday",dict(pick="Abstain",status="observed",gap=-1),"Abstained"),
                               ("news_exits",dict(status="pending",checks=[{"Quote check":"skew"}]),"Unpaired"),
                               ("ulcc_forward",dict(status="unscored"),"Unpaired")]:
            self.assertEqual(describe(key,row,self.due,self.due),(status,None))

    def test_return_units(self):
        data = [("ulcc_forward",dict(status="measured",net=-.1,gap=.2),-.1),
                ("afternoon_context",({"Status":"Measured","Model":1.5,"SPY":1.25},[]),.25),
                ("disclosed_outcome",dict(status="measured",gap_pp=0),0)]
        for key,row,expected in data:
            self.assertEqual(describe(key,row,self.due,self.due),("Scored",expected))

    def test_no_early_result(self):
        with self.assertRaises(ValueError):
            describe("named_purchases",dict(status="measured",gap_pp=.1),
                     self.due-timedelta(seconds=1),self.due)
