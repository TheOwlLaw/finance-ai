from unittest import TestCase
from analysis.sec_guidance_forward import select, score, stamp, MIN

PREV = dict(date="2026-12-28",open="09:30",close="16:00")
DAY = dict(date="2026-12-29",open="09:30",close="16:00")


def doc(direction="raised",minute=-6):
    seen = (stamp(DAY,"open")+minute*MIN).isoformat()
    ex = dict(content_observed_at=seen,text_truncated=False,content_hash="hash",
              guidance_statements=[dict(statement_direction=direction)])
    return dict(symbol="ABC",form="8-K",items=["2.02"],filed_on=PREV["date"],
                content_observed_at=seen,accession="a",exhibits=[ex])


class GuidanceTests(TestCase):
    def test_asof_and_duplicates(self):
        row = select([doc(),doc(),doc("lowered",-4)],PREV,DAY)
        self.assertEqual(row["ABC"]["direction"],"raised")
        self.assertEqual(len(row["ABC"]["evidence"]),1)
        self.assertFalse(select([doc(),doc("lowered")],PREV,DAY))
        self.assertFalse(select([doc("reaffirmed")],PREV,DAY))
        self.assertFalse(select([doc(minute=-1445)],PREV,DAY))

    def test_late_backfill_and_incomplete(self):
        d = doc()
        d["filed_on"]="2026-12-17"
        self.assertFalse(select([d],PREV,DAY))
        d = doc()
        d["exhibits"][0]["text_truncated"]=True
        self.assertFalse(select([d],PREV,DAY))

    def test_lowered_is_long_counterfactual_only(self):
        def quote(t,p):
            return dict(t=t,bp=p-.01,ap=p+.01,bs=1,**{"as":1})
        call = dict(day=DAY,signals=select([doc("lowered")],PREV,DAY))
        raw = {k:{"ABC":quote(t,p),"SPY":quote(t,100)} for k,t,p in [
            ("first","2026-12-29T14:36:59Z",100),("last","2026-12-29T20:59:54Z",99)]}
        row = score(call,raw)["ABC"]
        self.assertAlmostEqual(row["gross_pp"],-1)
        self.assertLess(row["long_net_pp"],-1)
        del raw["last"]["SPY"]
        self.assertIsNone(score(call,raw)["ABC"]["gross_pp"])
