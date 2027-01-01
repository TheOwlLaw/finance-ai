import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis import peer_forward as p


class PeerForward(unittest.TestCase):
    def test_no_backfill(self):
        cal = p.load(p.Path(p.__file__).with_name("breadth_registration.json"))["calendar"]
        deadline = p.stamp(cal[127],"open")
        with TemporaryDirectory() as tmp, patch.object(p,"utc_now",return_value=deadline), patch("analysis.breadth_forward.clients") as client:
            self.assertEqual(p.report(p.Path(tmp),True),[dict(session="2026-12-30",call="missed")])
            client.assert_not_called()

    def test_first_call_and_score(self):
        cal = p.load(p.Path(p.__file__).with_name("breadth_registration.json"))["calendar"]
        start = p.stamp(cal[127],"open")-p.timedelta(hours=1)
        rng = p.np.random.default_rng(12)
        def raw(days):
            return {s:[dict(t=d["date"]+"T05:00:00Z",o=100,h=130,l=70,c=(
                80 if s=="DBC" and d in cal[126:128] else 100+rng.normal())) for d in days] for s in p.ALL}
        with TemporaryDirectory() as tmp, patch.object(p,"utc_now",return_value=start) as clock:
            root = p.Path(tmp)
            def store(key,days):
                p.publish(root/p.ROOT/(key+".json"),dict(pin=p.RULE,name=key,
                          observed=clock.return_value.isoformat(),raw=raw(days)))
            store("2026-12-30",cal[63:127])
            self.assertEqual(p.report(root,True)[0]["call"],"weak")
            clock.return_value += p.timedelta(hours=9)
            store("2026-12-30-score",cal[127:128])
            self.assertEqual(p.summary(p.report(root))["groups"]["weak"]["below"],1)
