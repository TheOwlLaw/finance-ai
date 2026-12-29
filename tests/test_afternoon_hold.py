from unittest import TestCase
from analysis.afternoon_hold import replay,at,FUNDS


def session(day,target,price):
    def quotes(t):
        return {s:dict(time=at(day,t).isoformat(),bid=price if s=="QQQ" else 100,
                       ask=price if s=="QQQ" else 100) for s in FUNDS}
    return dict(day=day,target=target,status="measured",entry=quotes("12:59:59"),exit=quotes("15:49:59"))


class HoldTests(TestCase):
    def test_overnight_and_fees(self):
        rows = [session("2026-12-29","QQQ",100),session("2026-12-30","QQQ",110)]
        daily,matched,hold,between,spy,*_ = replay(rows)
        f = 9990/10010
        self.assertEqual([r["fills"] for r in (daily,matched,hold,between,spy)],[4,4,2,6,2])
        self.assertAlmostEqual(hold["gap_pp"],10*f)
        self.assertAlmostEqual(daily["gap_pp"],100*(f*f-f))
        self.assertAlmostEqual(matched["gap_pp"],daily["gap_pp"])
        self.assertAlmostEqual(between["gap_pp"],100*(f**3-f))

    def test_change_at_entry_and_missing(self):
        a,b = session("2026-12-29","QQQ",100),session("2026-12-30","RSP",110)
        self.assertAlmostEqual(replay([a,b],0)[2]["gap_pp"],10)
        with self.assertRaises(ValueError):
            replay([a,a])
        b["status"]="unavailable"
        with self.assertRaises(ValueError):
            replay([a,b])
