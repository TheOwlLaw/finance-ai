import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
from finance_ai.models import SourceRecord
from finance_ai.intelligence import CompanyAssetIntelligence
from finance_ai.providers.official import WhiteHouseAdapter
from finance_ai.providers.feeds import article_publication_time, article_body_text


class ArticleTimeTests(unittest.TestCase):
    def test_official_brand_names_match_without_common_word_substrings(self):
        intelligence = CompanyAssetIntelligence.from_json(
            Path(__file__).resolve().parents[1] / 'config/company_intelligence.json'
        )
        def names(text):
            return {hit.symbol for hit in intelligence.analyze('', text, datetime.now(timezone.utc))
                    if hit.mechanism == 'explicit_company_mention'}
        self.assertEqual(names('Google, Intel and Zoom Communications named Microsoft.'),
                         {'GOOGL', 'INTC', 'ZM', 'MSFT'})
        self.assertEqual(names('Gather intel from Intelligence and zoom in.'), set())

    def test_article_body_excludes_navigation_scripts_and_related_cards(self):
        html=b'<nav>Buy NAV</nav><div class="entry-content"><p>Company ABC</p><div>receives contract</div><script>Buy XYZ</script><style>hidden</style></div><aside>Related DEF</aside>'
        text,truncated=article_body_text(html)
        self.assertEqual(text,'Company ABC receives contract')
        self.assertFalse(truncated)
        self.assertTrue(article_body_text(html,5)[1])
        self.assertEqual(article_body_text(b'<div class="entry-content">unclosed'),('',False))

    def test_releases_are_discovered_from_official_listing(self):
        listing=b'<a href="/releases/2026/12/energy-announcement/">Synthetic energy announcement</a>'
        article=b'<meta property="article:published_time" content="2026-12-15T20:13:33+00:00"><div class="entry-content">Company ABC receives contract</div>'
        with patch('finance_ai.providers.official.fetch_bytes',side_effect=[listing,article]):
            rows=WhiteHouseAdapter('test').fetch()
        self.assertEqual(len(rows),1)
        self.assertIn('/releases/',rows[0].canonical_url)
        self.assertIsNotNone(rows[0].published_at)
        self.assertEqual(rows[0].summary,'Company ABC receives contract')
        self.assertTrue(rows[0].source_metadata['article_text_captured'])

    def test_enriched_record_is_available_only_after_article_capture(self):
        listing=b'<a href="/releases/2026/12/energy-announcement/">Synthetic energy announcement</a>'
        article=b'<meta property="article:published_time" content="2026-12-15T20:13:33+00:00"><div class="entry-content">Company ABC receives contract</div>'
        seen_listing=datetime.fromisoformat('2026-12-15T20:14:00+00:00')
        seen_article=datetime.fromisoformat('2026-12-15T20:14:03+00:00')
        with patch('finance_ai.providers.official.fetch_bytes',side_effect=[listing,article]), patch(
                'finance_ai.providers.official.utc_now',
                side_effect=[seen_listing, seen_listing, seen_article]):
            record=WhiteHouseAdapter('test').fetch()[0]
        self.assertEqual(record.retrieved_at, seen_article)
        self.assertEqual(record.source_metadata['listing_observed_at'], seen_listing.isoformat())
        self.assertEqual(record.source_metadata['article_observed_at'], seen_article.isoformat())

    def test_article_requests_are_bounded_cached_and_evidence_is_retained(self):
        now=datetime.now(timezone.utc)
        rows=[SourceRecord('White House',str(i),f'https://www.whitehouse.gov/remarks/2026/12/example-{i}/',
              'Synthetic official statement','Statement',None,None,now,b'listing') for i in range(3)]
        from dataclasses import replace
        rows[2]=replace(rows[2],canonical_url=rows[2].canonical_url.replace('/2026/12/','/2025/01/'))
        rows=[rows[2],rows[0],rows[1]]
        payload=b'<meta property="article:published_time" content="2026-12-15T20:13:33+00:00">'
        adapter=WhiteHouseAdapter('test')
        with patch('finance_ai.providers.official.HtmlOfficialAdapter.fetch',return_value=rows), patch(
                'finance_ai.providers.official.fetch_bytes',return_value=payload) as fetch:
            first=adapter.fetch()
            self.assertEqual(fetch.call_count,2)
            self.assertIsNone(first[2].published_at)
            self.assertIn('/2025/01/',first[2].canonical_url)
            second=adapter.fetch()
            self.assertEqual(fetch.call_count,3)
            self.assertTrue(all(r.published_at is not None for r in second))
            self.assertEqual(second[0].raw_content,payload)
            self.assertIn('listing_sha256',second[0].source_metadata)

    def test_slow_polls_prioritize_unseen_then_rotate_oldest(self):
        from datetime import timedelta
        now = datetime(2026, 12, 16, 12, tzinfo=timezone.utc)
        rows = [SourceRecord('White House', str(i), f'https://www.whitehouse.gov/releases/2026/12/story-{i}/',
                             'Synthetic article', '', None, None, now, b'listing') for i in range(6)]
        adapter = WhiteHouseAdapter('test')
        payload = b'<meta property="article:published_time" content="2026-12-15T20:13:33+00:00">'
        with patch('finance_ai.providers.official.HtmlOfficialAdapter.fetch', return_value=rows), patch(
                'finance_ai.providers.official.utc_now') as clock, patch(
                'finance_ai.providers.official.fetch_bytes', return_value=payload) as fetch:
            for cycle, indexes in enumerate(((0,1), (2,3), (4,5), (0,1), (2,3), (4,5))):
                clock.return_value = now + timedelta(minutes=11*cycle)
                fetch.reset_mock()
                result = adapter.fetch()
                self.assertEqual([c.args[0] for c in fetch.call_args_list],
                                 [rows[i].canonical_url for i in indexes])
                self.assertEqual(sum(r.published_at is not None for r in result), min(6,2*(cycle+1)))
            self.assertEqual(result[0].source_metadata['article_observed_at'],
                             (now+timedelta(minutes=33)).isoformat())

    def test_only_unambiguous_publication_metadata_is_used(self):
        meta=b'<meta property="article:published_time" content="2026-12-15T20:13:33+00:00">'
        self.assertEqual(article_publication_time(meta).isoformat(),'2026-12-15T20:13:33+00:00')
        self.assertIsNone(article_publication_time(b'<meta property="article:modified_time" content="2026-12-15T20:13:33+00:00">'))
        self.assertIsNone(article_publication_time(meta+meta.replace(b'20:13',b'21:13')))
        self.assertIsNone(article_publication_time(meta.replace(b'+00:00',b'')))
