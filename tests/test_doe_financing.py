from tempfile import TemporaryDirectory
from unittest import TestCase
from finance_ai.doe_financing import collect, recent, extract, SITE

PAGE = """<h1>Loan</h1><time datetime="2026-12-16T17:29:11Z"></time>
<p>The conditional loan commitment of up to <b>$4.3 billion</b> supports expansion.</p>"""


class FinancingTests(TestCase):
    def test_terms(self):
        self.assertEqual(extract(PAGE)[2:4],('$4.3 billion','Conditional, Upper limit'))
        self.assertIn('Multiple amounts',extract(PAGE.replace('expansion','$2 million'))[3])
        with self.assertRaises(ValueError):
            extract(PAGE.replace('loan','donation'))

    def test_revisions_preserve_first_receipt(self):
        page = PAGE
        def download(url,*args,**kwargs):
            if url == SITE+'/newsroom':
                return b'<a href="/articles/new-loan-release"><a href="https://other.com/articles/new-loan-x">'
            self.assertEqual(url,SITE+'/articles/new-loan-release')
            return page.encode()
        with TemporaryDirectory() as root:
            self.assertEqual(collect(root,download),1)
            initial = recent(root)
            self.assertEqual(collect(root,download),0)
            self.assertEqual(recent(root),initial)
            page = PAGE.replace('4.3','4.1')
            self.assertEqual(collect(root,download),1)
            self.assertEqual(len(recent(root)),2)
            self.assertIn(initial[0],recent(root))
