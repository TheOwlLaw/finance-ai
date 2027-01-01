from unittest import TestCase
from analysis import dal_window as study


class DeltaTests(TestCase):
    def setUp(self):
        self.days = study.calendar()
        self.start = study.stamp(self.days[0],"open")
        self.end = study.stamp(self.days[-1],"close")
        self.times = []

    def quote(self, when):
        self.times.append(when)
        point = {s:dict(time=(when-study.timedelta(seconds=1)).isoformat(),bid=100,ask=100.01)
                 for s in study.PLAN["tickers"]}
        if when.date()==self.end.date():
            point["DAL"].update(bid=102, ask=102.01)
        return point

    def test_registration_and_early_wait(self):
        self.assertEqual(study.digest(study.load(study.FILE)), study.PIN)
        self.assertEqual(study.replay(self.days,self.start,self.quote)["status"],"waiting")
        self.assertFalse(self.times)

    def test_first_pass_only(self):
        def sample(when):
            q = self.quote(when)
            if len(self.times)==1:
                q["DAL"]["bid"] = 98
            return q
        result = study.replay(self.days,self.end+study.timedelta(hours=1),sample)
        self.assertTrue(result["passed"])
        self.assertEqual(result["minute"],6)
        self.assertEqual(len(self.times),4)
        self.assertLess(result["excess"]["50"]["SPY"],result["excess"]["10"]["SPY"])

    def test_no_retry_after_stale_confirmation(self):
        def sample(when):
            q = self.quote(when)
            q["JETS"]["time"] = self.times[0].isoformat() if len(self.times)>1 else q["JETS"]["time"]
            return q
        self.assertEqual(study.replay(self.days,self.end,sample)["status"],"confirmation failed")
        self.assertEqual(len(self.times),2)

    def test_no_trade(self):
        def sample(when):
            return dict(self.quote(when),SPY={"error":"missing"})
        self.assertEqual(study.replay(self.days,self.end,sample)["status"],"no eligible minute")
        self.assertEqual(len(self.times),10)
