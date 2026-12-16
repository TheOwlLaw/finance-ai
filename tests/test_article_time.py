import unittest
from finance_ai.providers.feeds import article_publication_time


class ArticleTimeTests(unittest.TestCase):
    def test_only_unambiguous_publication_metadata_is_used(self):
        meta=b'<meta property="article:published_time" content="2026-12-15T20:13:33+00:00">'
        self.assertEqual(article_publication_time(meta).isoformat(),'2026-12-15T20:13:33+00:00')
        self.assertIsNone(article_publication_time(b'<meta property="article:modified_time" content="2026-12-15T20:13:33+00:00">'))
        self.assertIsNone(article_publication_time(meta+meta.replace(b'20:13',b'21:13')))
        self.assertIsNone(article_publication_time(meta.replace(b'+00:00',b'')))
