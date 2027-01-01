import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis import breadth_forward as b


class Forward(unittest.TestCase):
    def setUp(self):
        self.reg = b.load(b.Path(b.__file__).with_name("breadth_registration.json"))
        self.days = [d["date"] for d in self.reg["calendar"][:127]]
        self.bars = {s:{d:dict(c=10) for d in self.days}
                     for s in self.reg["strategy"]["symbols"]+self.reg["peers"]}
        self.bars["DBC"][self.days[-1]]["c"] = 15

    def test_boundary(self):
        for i,s in enumerate(self.reg["peers"],1):
            self.bars[s][self.days[-1]]["c"] = 11
            pick = b.decide(self.reg,self.days,self.bars)
            self.assertEqual(pick["filtered"],"DBC" if i>=3 else "SPY")

    def test_costs(self):
        pick = b.decide(self.reg,self.days,self.bars)
        score = b.score([(pick,dict(SPY=1,DBC=1.1))]*3,30)
        factor = .997/1.003
        self.assertAlmostEqual(score["rotation"],100*((1.1*factor)**3-1))
        self.assertAlmostEqual(score["benchmark"],100*(factor**3-1))
        self.assertEqual(score["filtered"],score["benchmark"])

    def test_missed(self):
        deadline = b.stamp(self.reg["calendar"][127],"open")
        with TemporaryDirectory() as tmp, patch.object(b,"utc_now",return_value=deadline), patch.object(b,"clients") as client:
            self.assertEqual(b.report(b.Path(tmp),True)["status"],"missed")
            client.assert_not_called()

    def test_late_archive(self):
        cal = self.reg["calendar"]
        deadline = b.stamp(cal[127],"open")
        with TemporaryDirectory() as tmp:
            root = b.Path(tmp)
            b.publish(root/b.ROOT/"127.json",dict(pin=b.PIN,name="127",observed=deadline.isoformat()))
            with self.assertRaises(ValueError):
                b.evidence(root,"127",cal[:127],[],deadline,False,deadline)

    def test_full_replay(self):
        def window(root,name,calendar,names,now,online,deadline=None):
            if deadline:
                bars = {s:{d:dict(c=10) for d in self.days} for s in names}
                bars["DBC"][self.days[-1]]["c"] = 14
                if name!="127":
                    for s in self.reg["peers"]:
                        bars[s][self.days[-1]]["c"] = 11
                return self.days,bars
            self.assertEqual(len(calendar),22)
            prices = {s:{0:dict(o=10),21:dict(o=10)} for s in names}
            prices["DBC"][21]["o"] = 9 if name=="exit-127" else 12
            return [0,21],prices

        with patch.object(b,"evidence",side_effect=window):
            report = b.report(b.Path.cwd())
        self.assertEqual(report["status"],"passed")
        self.assertEqual([x["filtered"] for x in report["calls"]],["SPY","DBC","DBC"])
        for fee in (10,30):
            values = report["scores"][str(fee)]
            factor = ((10000-fee)/(10000+fee))**3
            self.assertAlmostEqual(values["filtered"],100*(1.44*factor-1))
            self.assertAlmostEqual(values["rotation"],100*(.9*1.44*factor-1))
            self.assertAlmostEqual(values["benchmark"],100*(factor-1))
