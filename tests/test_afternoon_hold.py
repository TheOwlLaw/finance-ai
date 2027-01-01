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

    def test_exact_average_matches_enumeration(self):
        from itertools import combinations
        from statistics import mean
        from analysis.afternoon_hold import attribution
        rows = [session(f"2026-12-{i+1:02}",s,100) for i,s in enumerate(["QQQ","RSP","RSP","QQQ"])]
        for row,price in zip(rows,[106,94,95,105]):
            row["exit"]["QQQ"].update(bid=price,ask=price)
        for fee in (0,10):
            parts = attribution(rows,fee)
            daily = replay(rows,fee)[0]
            possibilities = []
            for ids in combinations(range(4),2):
                changed = [dict(r,target="QQQ" if i in ids else "RSP") for i,r in enumerate(rows)]
                possibilities.append(replay(changed,fee)[0]["return_pct"])
            self.assertAlmostEqual(parts["timing"],daily["return_pct"]-mean(possibilities))
            self.assertAlmostEqual(parts["timing"]+parts["allocation"]+parts["schedule"],daily["gap_pp"])
            self.assertAlmostEqual(parts["fixed_gap"],parts["equal_gap"])

    def test_only_one_fund_has_no_timing_effect(self):
        from analysis.afternoon_hold import attribution
        for s in ("QQQ","RSP"):
            rows = [session("2026-12-29",s,100),session("2026-12-30",s,110)]
            parts = attribution(rows)
            self.assertAlmostEqual(parts["timing"],0)
            self.assertAlmostEqual(parts["fixed_gap"],0)
