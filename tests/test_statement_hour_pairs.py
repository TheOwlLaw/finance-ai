from datetime import timedelta
from types import SimpleNamespace
from unittest import TestCase
from analysis.statement_hour_pairs import START, identify, report


class StatementSearchTests(TestCase):
    def test_publisher_not_issuer(self):
        def row(title):
            return SimpleNamespace(title=title,published_at=START-timedelta(minutes=2),retrieved_at=START)
        hits = identify([row("Trump praises NVIDIA - Example"),row("Trump praises NVIDIA - Example"),
                         row("Weather report - Microsoft"),row("Pineapple market outlook - News")],START)
        self.assertEqual(len(hits),3)
        self.assertEqual([v["symbols"] for v in hits.values() if v["symbols"]],[["NVDA"]])
        self.assertEqual(sum(v["support"] for v in hits.values()),1)

    def test_partial_request_excluded(self):
        base = dict(slot=0,anchor=START.isoformat(),end=START.isoformat(),query="test",
                    hits=dict(standard=[],hour=["x"]),details=dict(standard={},hour={
                    "x":dict(symbols=["NVDA"],support=False)}))
        result = report([base],1)
        self.assertEqual(result["symbols"]["hour_only"],1)
        self.assertEqual(result["support"]["hour_only"],0)
        self.assertEqual(report([dict(base,error="timeout")],1)["fresh"]["excluded"],1)
