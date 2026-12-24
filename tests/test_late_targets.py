from unittest import TestCase
from analysis.late_targets import BASKET, PIN, select, score
from finance_ai.forecast_outcomes import validate
from finance_ai.timeutils import parse_timestamp


class LateTargets(TestCase):
    def test_first_version_and_cutoff(self):
        plan = dict(issuers=["DIS"],names={"DIS":["Disney"]})
        def row(key, title="Firm Adjusts Disney Price Target to $150 From $120", end="2026-12-23T19:00:00Z"):
            return key,"v","DIS",title,"2026-12-23T12:00:00Z",end
        rows = [row("1","Firm Raises Disney Price Target"),row("1"),
                row("2",end="2026-12-23T18:00:00Z"),row("3",end="2026-12-24T00:00:01Z"),
                row("4","Firm Adjusts Disney Price Target to $99 From $120"),row("5"),row("6")]
        self.assertEqual(select(rows,plan)["DIS"][0],"5")

    def test_equal_weight_and_source(self):
        raw = {s:[dict(t="2026-12-24T05:00:00Z",o=100,c=103 if s=="DIS" else 100)]
               for s in (*BASKET,"SPY")}
        now = parse_timestamp("2026-12-24T18:17:00Z")
        record = dict(status="scored",key="targets",source=PIN,raw=raw,checked=now.isoformat(),**score(raw))
        gap,hit = validate("targets",record,now)
        self.assertAlmostEqual(gap,101*.999/1.001-100)
        self.assertTrue(hit)
        with self.assertRaises(ValueError):
            validate("targets",dict(record,source="wrong"),now)
        del raw["COST"]
        with self.assertRaises(KeyError):
            score(raw)
