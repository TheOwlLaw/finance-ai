from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch,Mock
from analysis import credit_replication as study
from analysis.credit_replication import cf


class Replication(TestCase):
    def test_registration(self):
        reg=cf.load(study.FILE)
        self.assertEqual(cf.digest(reg),study.PIN)
        self.assertEqual(reg["calendar"][127]["date"],"2026-12-29")
        self.assertLess(cf.parse_timestamp(reg["observed"]),cf.stamp(reg["calendar"][127],"open"))

    def test_replay_and_deadline(self):
        reg=cf.load(study.FILE)
        cal=reg["calendar"]
        def prices(m,calendar,strategy):
            dates=[d["date"] for d in calendar]
            return dates,{s:{d:dict(o=1,c=1) for d in dates} for s in strategy["symbols"]+["HYG","IEI"]}
        days,bars=prices(None,cal[:127],reg["strategy"])
        reg.update(initial=cf.decide(days,bars,reg["strategy"]),panel=cf.digest(bars))
        broker=Mock()
        broker.calendar.return_value=cal
        now=cf.stamp(cal[128],"open")
        broker.clock.return_value={"timestamp":now.isoformat()}
        with TemporaryDirectory() as tmp, patch.object(study,"PIN",cf.digest(reg)), patch.object(study,"FILE",Path(tmp)/"plan.json"), patch.object(cf,"prices",prices), patch.object(cf,"clients",return_value=(broker,Mock())) as clients, patch.object(cf,"utc_now",return_value=now):
            root=Path(tmp)
            (root/study.ROOT).mkdir(parents=True)
            cf.publish(study.FILE,reg)
            cf.publish(root/study.ROOT/"initial.json",dict(bars=bars))
            self.assertEqual(study.refresh(root)["late"],[cal[128]["date"]])
            clients.assert_not_called()
            result=study.refresh(root,True)
            self.assertEqual(result["completed"],1)
            self.assertEqual(result["late"],[cal[128]["date"]])
            self.assertEqual(result,study.refresh(root))
            self.assertEqual(result["scores"]["10"]["challenger"],result["scores"]["10"]["spy"])
            clients.assert_called_once()
