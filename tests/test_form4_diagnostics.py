from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from finance_ai.form4_diagnostics import owners, owner_id, reason, INTAKE
from finance_ai.afternoon_breadth import store


class Diagnostics(TestCase):
    def test_unique_buyers(self):
        self.assertEqual(owners(['001', '1', '002', None, '0', 'abc']), (2, 3))

    def test_evidence(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            item = dict(result=dict(document='a'))
            self.assertIsNone(owner_id(root, '1', item))
            folder = root/INTAKE/'owners'
            folder.mkdir(parents=True)
            store(folder/'1.json', dict(document='a', owner='12'))
            self.assertEqual(owner_id(root, '1', item), '12')
            item['result']['document'] = 'b'
            with self.assertRaises(ValueError):
                owner_id(root, '1', item)

    def test_quote_checks(self):
        q = dict(time='2026-12-17T14:35:00Z', bid=100, ask=100.01)
        for stock, label in [(q,'Passed'), (dict(q,ask=101),'Wide spread'),
                             (dict(error='missing'),'No valid quote'),
                             (dict(q,time='2026-12-17T14:34:54Z'),'Time mismatch')]:
            self.assertEqual(reason(dict(SPY=q,ABC=stock),'ABC'), label)
        self.assertEqual(reason(dict(SPY=dict(error='missing'),ABC=q),'ABC'), 'SPY failed')
