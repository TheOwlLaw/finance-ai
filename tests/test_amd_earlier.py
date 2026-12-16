import unittest
from unittest.mock import patch

from finance_ai.amd_earlier import historical_release, pair


class EarlierTests(unittest.TestCase):
    def test_annual_amount_is_not_quarterly(self):
        text = ('AMD Reports Fourth Quarter and Annual 2019 Financial Results '
                'Annual revenue was $8.7 billion. For the fourth quarter of 2019, '
                'the Company reported revenue of $2.31 billion. Net revenue $ 2,311 $ 1,000 '
                'For the first quarter 2020, AMD expects revenue to be approximately '
                '$2.2 billion, plus or minus $100 million.')
        self.assertEqual(historical_release(text), (8079, 2311, 8080, 2300))

    def test_preliminary_release_breaks_pair(self):
        docs = [dict(accession=str(i), filed_on=f'2022-0{i}-01',
                     exhibits=[dict(content_hash='test', text_content='test')]) for i in (1,2,3)]
        with patch('finance_ai.amd_earlier.historical_release',
                   side_effect=[(1, 1000, 2, 1200), None, (2, 1500, 3, 1700)]):
            self.assertEqual([r['status'] for r in pair(docs)], ['unpaired','unresolved','unpaired'])
