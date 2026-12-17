from unittest import TestCase
from finance_ai.official_review import review


class ReviewTests(TestCase):
    def test_mentions_have_no_direction(self):
        item = review("Trump's investment team sold Apple and bought Intel - News")
        self.assertEqual(item, dict(category='Investment team', mentions=['Apple', 'Intel']))
        self.assertEqual(review('Trump bought Nvidia and Palantir - Oracle')['mentions'],
                         ['Nvidia', 'Palantir'])

    def test_context(self):
        self.assertIsNone(review("Trump's nominee bought Oracle shares"))
        self.assertIsNone(review('Trump bought Apple?'))
        self.assertEqual(review('Tracking Trump stock trades')['category'], 'Trading coverage')
