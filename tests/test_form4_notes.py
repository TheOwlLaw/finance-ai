from hashlib import sha256
from unittest import TestCase
from finance_ai.form4_notes import context, extract
from test_form4_intake import DOC


class NotesTests(TestCase):
    def test_reference_scope(self):
        raw = DOC.replace(b'</transactionShares>', b'<footnoteId id="F1"/></transactionShares>')
        with self.assertRaises(ValueError):
            extract(raw, 123, sha256(raw).hexdigest())
        raw = raw.replace(b'</ownershipDocument>', b'<footnotes><footnote id="F1">Open market</footnote>'
                          b'<footnote id="F2">ESPP</footnote></footnotes></ownershipDocument>')
        data = extract(raw, 123, sha256(raw).hexdigest())
        self.assertEqual(context(data), 'Open market mentioned')
        self.assertEqual(data['other'], ['ESPP'])
        with self.assertRaises(ValueError):
            extract(raw, 123, 'wrong')

    def test_flags(self):
        self.assertEqual(context(None), 'Pending review')
        self.assertEqual(context(dict(linked=[])), 'No linked note')
        self.assertEqual(context(dict(linked=['Open market via Employee Share Purchase Plan'])),
                         'Employee plan mentioned')
        self.assertEqual(context(dict(linked=['Subscription Agreement'])), 'Financing mentioned')
