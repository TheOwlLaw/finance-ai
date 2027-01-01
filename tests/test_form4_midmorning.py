from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import Mock

from analysis.form4_midmorning import latest, normalize, NY


class MorningTests(TestCase):
    def setUp(self):
        self.when = datetime(2026, 12, 16, 10, 30, tzinfo=NY)
        self.market = Mock(feed="sip")

    def page(self, lag, token=None):
        return dict(quotes={"PLUG": [dict(t=(self.when - timedelta(seconds=lag)).isoformat(),
                                           bp=10, ap=10.01, bs=1, **{"as": 2})]},
                    next_page_token=token)

    def test_keep_latest_across_pages(self):
        self.market._get.side_effect = [self.page(1, "second"), self.page(2)]
        rows = latest(self.market, self.when)
        self.assertEqual(rows["PLUG"], self.page(1)["quotes"]["PLUG"][0])

    def test_invalid_source(self):
        for pages in ([self.page(0)], [self.page(16)], [self.page(2, "x"), self.page(1)],
                      [self.page(1, "x"), self.page(2, "x")]):
            self.market._get.side_effect = pages
            with self.assertRaises(ValueError):
                latest(self.market, self.when)

    def test_bad_quote(self):
        q = self.page(1)["quotes"]["PLUG"][0]
        for bad in (None, dict(q, bs=0), dict(q, ap=8), dict(q, bp=float("nan"))):
            self.assertIn("error", normalize(bad))
