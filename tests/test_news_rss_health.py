from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from analysis import statement_hour_pairs as study


class FeedHealth(TestCase):
    def fetch(self,payload):
        adapter = study.news_sources("test")[1]
        with patch.object(adapter,"_download",return_value=payload):
            return adapter._fetch_rss_fallback(RuntimeError())

    def test_valid_empty_distinct_from_failed_feed(self):
        self.assertEqual(self.fetch(b"<rss><channel/></rss>"),[])
        for payload in (b"<html/>",b"<rss/>",b"<rss><channel><error/></channel></rss>",
                        b"<rss><channel><item/></channel></rss>"):
            with self.assertRaises(ValueError):
                self.fetch(payload)

    def test_undated_batch_excluded(self):
        with TemporaryDirectory() as tmp, patch.object(study,"BASE",Path(tmp)), patch.object(
                study,"utc_now",return_value=study.START), patch(
                "finance_ai.providers.news.fetch_bytes",
                return_value=b"<rss><channel><item><title>News</title></item></channel></rss>"):
            study.capture(0)
            row = study.load(Path(tmp)/"000.json")
            self.assertEqual(row["coverage"]["standard"],dict(selected=1,dated=0))
            self.assertEqual(study.report([row],1)["fresh"]["excluded"],1)

    def test_empty_pair_counts_as_success_and_replays(self):
        with TemporaryDirectory() as tmp, patch.object(study,"BASE",Path(tmp)), patch.object(
                study,"utc_now",return_value=study.START), patch(
                "finance_ai.providers.news.fetch_bytes",return_value=b"<rss><channel/></rss>"):
            study.capture(0)
            row = study.load(Path(tmp)/"000.json")
            self.assertEqual(row["coverage"],{k:dict(selected=0,dated=0) for k in study.LABELS})
            self.assertEqual(study.report([row],1)["fresh"]["paired"],1)
            row["coverage"]["hour"]["dated"] = 1
            with self.assertRaises(ValueError):
                study.verify(row)
