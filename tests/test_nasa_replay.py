from unittest import TestCase
from finance_ai.nasa_replay import candidate


class ReplayTests(TestCase):
    row = dict(id=1,link='https://www.nasa.gov/news-release/test/',
               title=dict(rendered='NASA Awards Launch Service'),
               content=dict(rendered='NASA has selected Rocket Lab USA Inc. of Long Beach, California, to launch a satellite.'),
               date_gmt='2025-05-14T12:00:00',modified_gmt='2025-05-14T18:00:00')

    def test_modified_cutoff(self):
        result = candidate(self.row)
        self.assertEqual((result['variant'],result['symbol'],result['eligible']),('location','RKLB',True))
        for stamp in ['2025-05-14T18:00:01','2025-05-14T11:59:59']:
            self.assertFalse(candidate(dict(self.row,modified_gmt=stamp))['eligible'])

    def test_reject_mentions_and_ambiguous_recipients(self):
        text = self.row['content']['rendered']
        for body in ['If '+text,text+' '+text,'The contractor will modify a Boeing aircraft.']:
            self.assertIsNone(candidate(dict(self.row,content=dict(rendered=body))))
        self.assertIsNone(candidate(dict(self.row,link='https://example.org/')))
        self.assertIsNone(candidate(dict(self.row,title=dict(rendered='NASA Mission Update'))))
