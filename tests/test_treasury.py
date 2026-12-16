import unittest
from unittest.mock import patch

from finance_ai.providers.official import TreasuryAdapter


class TreasuryTests(unittest.TestCase):
    def fetch(self, *cards):
        html = ''.join(
            f'<div><time datetime="{stamp}"></time><a href="/news/press-releases/readouts">Readout category</a>'
            f'<h3><a href="/news/press-releases/{key}/">Treasury release {key}</a></h3></div>'
            for key, stamp in cards
        ).encode()
        with patch('finance_ai.providers.official.fetch_bytes', return_value=html) as get:
            rows = TreasuryAdapter('test').fetch()
            get.assert_called_once()
            self.assertEqual(rows[0].raw_content, html)
            return rows

    def test_current_and_legacy_cards(self):
        rows = self.fetch(('sb0713', '2026-12-15T23:35:00Z'), ('sm2', '2025-01-01'),
                          ('jy3', '2024-01-01T09:00:00-05:00'))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0].published_at.isoformat(), '2026-12-15T23:35:00+00:00')
        self.assertIsNone(rows[1].published_at)
        self.assertEqual(rows[2].published_at.hour, 14)

    def test_conflict_and_unrecognized_listing(self):
        rows = self.fetch(('sb1', '2026-01-01T10:00:00Z'), ('sb1', '2026-01-02T10:00:00Z'))
        self.assertIsNone(rows[0].published_at)
        with self.assertRaisesRegex(ValueError, 'No Treasury'):
            self.fetch(('unknown1', '2026-01-01T10:00:00Z'))
