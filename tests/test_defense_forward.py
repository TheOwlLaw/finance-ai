from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis import defense_forward as d


class Defense(TestCase):
    cutoff = d.stamp(d.PLAN["days"][0],"open")-15*d.n.MIN

    def news(self,delay=1,age=10):
        received = self.cutoff-age*d.n.MIN
        return ("Precision strikes","https://www.whitehouse.gov/releases/example/",
                (received-delay*d.n.MIN).isoformat(),received.isoformat())

    def test_delay(self):
        for delay in (-1,16):
            self.assertFalse(d.select([self.news(delay)],self.cutoff))
        self.assertEqual(len(d.select([self.news(15)],self.cutoff)),1)

    def test_time_window(self):
        for age in (1440,-1):
            self.assertFalse(d.select([self.news(age=age)],self.cutoff))

    def test_repeat(self):
        self.assertFalse(d.select([self.news(),self.news(age=1500)],self.cutoff))

    def test_host(self):
        title,url,p,t = self.news()
        self.assertFalse(d.select([(title,url.replace(".gov/",".gov.example/"),p,t)],self.cutoff))

    def test_no_backfill(self):
        with TemporaryDirectory() as folder, patch.object(d.n,"utc_now",return_value=self.cutoff+15*d.n.MIN):
            self.assertEqual(d.report(d.Path(folder),None,True)[0]["status"],"missed")

    def test_both_required(self):
        with patch.object(d.n,"replay",side_effect=[dict(entered=1,gap_pp=.1),dict(entered=1,gap_pp=.2)]):
            self.assertFalse(d.compare(None,None,{})["won"])
        with patch.object(d.n,"replay",return_value=dict(entered=0,gap_pp=0)):
            self.assertEqual(d.compare(None,None,{})["status"],"unpaired")
