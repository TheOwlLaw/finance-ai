from pathlib import Path
import json
from unittest import TestCase
from finance_ai.headline_study import named_action


class SubjectTests(TestCase):
    def test_attribution(self):
        plan = json.loads(Path('config/issuer_headline_v2.json').read_text())
        self.assertEqual(set(plan['issuers']),set(plan['names']))
        for name in plan['names']['MSFT']:
            self.assertTrue(named_action(plan,'MSFT',name+' raises full-year revenue guidance'))
        for title in ['Microsoft wins $12 Million contract','Microsoft is awarded contract by City Hall']:
            self.assertTrue(named_action(plan,'MSFT',title))
        for title in ['Vendor wins contract with Microsoft','Microsoft awarded contract to Vendor',
                      'Microsoft partner raises guidance','Microsoft may win contract',
                      'Microsoft wins contract?', 'Apple raises outlook', 'Microsoft cuts staffing as Vendor wins contract']:
            self.assertFalse(named_action(plan,'MSFT',title))
