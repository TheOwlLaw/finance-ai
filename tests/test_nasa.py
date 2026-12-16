import json
from unittest import TestCase
from unittest.mock import patch

from finance_ai.models import Event, Exposure, DecisionLabel
from finance_ai.providers.official import NasaContractsAdapter
from finance_ai.research import ConservativeEventClassifier, ResearchPolicy
from finance_ai.timeutils import parse_timestamp


class NasaTests(TestCase):
    def test_source_and_observation_only(self):
        now = parse_timestamp('2026-12-09T22:00:00Z')
        row = dict(id=1, link='https://www.nasa.gov/news-release/example/',
                   date_gmt='2026-12-09T21:58:00', modified_gmt='2026-12-09T21:59:00',
                   title=dict(rendered='NASA Awards Services Contract'),
                   content=dict(rendered='<p>Contract award approved &amp; announced</p>'))
        rows = [row,dict(row,id=2,link='https://www.nasa.gov.example.com/news-release/foo'),
                dict(row,id=3,title=dict(rendered='NASA Invites Contract Proposals')),
                dict(row,id=4,date_gmt='2026-12-10T00:00:00',modified_gmt='2026-12-10T00:00:00')]
        with patch('finance_ai.providers.official.fetch_bytes',return_value=json.dumps(rows).encode()), patch(
                'finance_ai.providers.official.utc_now',return_value=now):
            record, = NasaContractsAdapter('test').fetch()
        self.assertEqual(record.summary,'Contract award approved & announced')
        self.assertEqual((record.provider_time-record.published_at).total_seconds(),60)
        self.assertFalse(record.source_metadata['recipient_verified'])
        event = Event('test',record.provider,record.external_id,record.canonical_url,record.title,record.summary,
                      record.published_at,record.provider_time,now,now,now,'hash',record.authority,
                      (Exposure('explicit_company_mention','XLI','mention'),),category=record.category)
        thesis, = ConservativeEventClassifier().classify(event,99,now,ResearchPolicy())
        self.assertEqual(thesis.label,DecisionLabel.NO_ACTION)
        self.assertTrue(any('procurement' in r for r in thesis.gate_reasons))
