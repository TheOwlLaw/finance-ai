from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.news_reconciliation import compare, fetch


class Reconciliation(TestCase):
    def test_first_capture(self):
        start = datetime(2026, 12, 23, tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        title = "Firm Adjusts Disney Price Target to $150 From $120"
        item = [title, start.isoformat(), start.isoformat(), ["DIS"], True]
        rows = dict.fromkeys("abcdef", item)
        rows["g"] = [title, start.isoformat(), end.isoformat(), ["DIS"], True]
        rows["h"] = [*item[:3], ["DIS", "WMT"], True]
        rows["i"] = [*item[:4], False]
        local = {key: (start + timedelta(hours=h), title, start, ["DIS"], start)
                 for key, h in zip("abc", [6, 7, 24])}
        local["d"] = (start, title, start, ["DIS"], None)
        local["e"] = (None, title, start, ["DIS"], start)
        result = compare(rows, local, start, end, {"DIS", "WMT"},
                         dict(issuers=["DIS"], names={"DIS": ["Disney"]}))
        expected = dict(within_6h=1, late=1, after_cutoff=1, conflict=2, absent=1, link_filtered=1)
        self.assertEqual(result["numeric_increases"], expected)
        self.assertEqual(result["articles"], dict(expected, absent=2, outside=1))

    @patch("analysis.news_reconciliation.sleep")
    def test_incomplete_pages(self, _):
        market = Mock()
        now = datetime.now(timezone.utc)
        market._get.return_value = dict(news=[], next_page_token="same")
        with self.assertRaisesRegex(ValueError, "cursor"):
            fetch(market, {"DIS"}, now, now)
        row = dict(id=1, headline="A", created_at="", updated_at="", symbols=["DIS"])
        market._get.return_value = dict(news=[row, dict(row, headline="B")])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            fetch(market, {"DIS"}, now, now)
