from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from analysis import company_first_rss as rss


class CompanySearchTests(TestCase):
    def test_first_receipt_duplicate_and_future(self):
        now = rss.END-rss.timedelta(hours=5)
        def hit(title):
            return SimpleNamespace(title=title,published_at=now,canonical_url="https://example.org/a",retrieved_at=now)
        with TemporaryDirectory() as folder, patch.object(rss,"fetch_rss") as fetch, patch.object(rss,"utc_now",return_value=now):
            root = Path(folder)
            fetch.return_value = [hit("Nvidia backed by Trump - A"),hit("Nvidia backed by Trump - B"),
                                  hit("Nvidia backs Trump")]
            rss.hourly(root,now)
            rss.hourly(root,now)
            self.assertEqual(fetch.call_count,1)
            last,rows = rss.review(root,now)
            self.assertEqual(last,(now,3))
            self.assertEqual([r["Company"] for r in rows],["NVDA"])
            with self.assertRaises(ValueError):
                rss.review(root,now-rss.timedelta(seconds=1))

    def test_shared_cooldown(self):
        with TemporaryDirectory() as folder, patch.object(rss,"paused_until",return_value=rss.END), patch.object(rss,"fetch_rss") as fetch:
            rss.hourly(Path(folder),rss.END-rss.timedelta(hours=1))
            fetch.assert_not_called()
