from datetime import datetime, timedelta, timezone
import unittest
from finance_ai.official_deals import group, mentions


class OfficialDealsTests(unittest.TestCase):
    def test_recap_alias_and_repeated_version(self):
        start = datetime(2026,12,1,tzinfo=timezone.utc)
        def row(day, url, text):
            return dict(observed=start+timedelta(days=day),published=start,url=url,summary=text)
        original = row(0,'first','Boeing finalized a $13.2 billion sale.')
        recap = row(1,'second','A $13200 million Boeing order supported jobs.')
        later = row(31,'third','Boeing signed a $13.2 billion contract.')
        items = group([later, recap, original, original])
        self.assertEqual(len(items),2)
        self.assertEqual(items[1]['sources'],['first','second'])
        self.assertEqual(items[1]['observed'],start)
        self.assertEqual(items[1]['dollars'],13200000000)

    def test_ambiguous_or_speculative(self):
        for text in ('A potential $2 billion Boeing order.', 'No $2 billion Boeing order.',
                     'Boeing awarded a $2 billion contract to a supplier.',
                     'A $2 billion Boeing order was cancelled.', 'Intel briefed the committee.',
                     'Boeing signed a $0 million sale.'):
            self.assertEqual(list(mentions(text)),[])
