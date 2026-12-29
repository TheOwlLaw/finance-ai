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

    def test_explicit_stock_requires_attribution_and_link(self):
        from analysis.statement_hour_pairs import attributed_stock
        url = "https://example.org/news"
        headline = "Trump urges investors to buy NVIDIA shares - Example"
        self.assertEqual(attributed_stock(headline,url)["symbol"],"NVDA")
        for text in ("Trump praises Apple", "Trump backs Amazon CEO", "Trump supports Intel stock?",
                     "Trump supports Intel stock - Satire", "Trump supports Intel stock - False - Example",
                     "Trump supports Intel stock, according to rumors"):
            self.assertIsNone(attributed_stock(text,url))
        self.assertIsNone(attributed_stock(headline,"http://example.org"))

    def test_replay_attribution_and_title(self):
        row = SimpleNamespace(title="Trump praises NVIDIA stock - Example",published_at=START,
                              retrieved_at=START,canonical_url="https://example.org/report")
        details = identify([row],START)
        sample = dict(slot=0,anchor=START.isoformat(),end=START.isoformat(),query="test",
                      evidence_version=1,hits=dict(standard=[],hour=list(details)),
                      details=dict(standard={},hour=details))
        self.assertEqual(report([sample],1)["explicit_stock"]["hour_only"],1)
        next(iter(details.values()))["stock"]["symbol"]="AAPL"
        with self.assertRaises(ValueError):
            report([sample],1)
