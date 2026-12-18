from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch

from finance_ai.providers.official import WhiteHouseAdapter
from finance_ai.providers.whitehouse_listing import listing_times


NOW = datetime(2026,12,18,15,0,tzinfo=timezone.utc)


def card(name, stamp):
    return (f'<li class="wp-block-post post"><a href="/releases/2026/12/{name}/">'
            f'Official announcement {name}</a><time datetime="{stamp}"></time></li>').encode()


class ListingTests(TestCase):
    def test_reject_ambiguous_and_future(self):
        a = card('one','2026-12-18T09:59:00-05:00')
        self.assertEqual(list(listing_times(a,NOW).values())[0].minute,59)
        for bad in (a+a, a.replace(b'</li>',b''),a.replace(b'</li>',b'<time></time></li>'),
                    a.replace(b'-05:00',b''),a.replace(b'09:59',b'10:59')):
            self.assertFalse(listing_times(bad,NOW))

    def test_prioritize_without_publishing(self):
        raw = b''.join(card(name,'2026-12-18T'+hour+':00:00-05:00')
                       for name,hour in [('old','06'),('new','09'),('middle','08')])
        with patch('finance_ai.providers.official.utc_now',return_value=NOW), patch(
                'finance_ai.providers.official.fetch_bytes',side_effect=[raw,b'no metadata',b'no metadata']) as fetch:
            records = WhiteHouseAdapter('test').fetch()
        self.assertEqual([r.args[0].split('/')[-2] for r in fetch.call_args_list[1:]],['new','middle'])
        self.assertEqual(len(records),3)
        self.assertTrue(all('listing_time_hint' in r.source_metadata and r.published_at is None for r in records))

    def test_missing_hint_before_stale(self):
        raw = (card('old', '2026-12-18T05:00:00Z') + card('unknown', '') +
               card('fresh', '2026-12-18T14:59:00Z'))
        with patch('finance_ai.providers.official.utc_now', return_value=NOW), patch(
                'finance_ai.providers.official.fetch_bytes', side_effect=[raw, b'', b'']) as fetch:
            WhiteHouseAdapter('test').fetch()
        self.assertEqual([r.args[0].split('/')[-2] for r in fetch.call_args_list[1:]],
                         ['fresh', 'unknown'])
