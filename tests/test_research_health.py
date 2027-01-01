from unittest import TestCase
from datetime import timedelta
from finance_ai.research_health import inspect,parse_timestamp


class HealthTests(TestCase):
    def test_form4(self):
        self.assertEqual(self.status('form4','attempted 3 pending 0 errors 0',60),'Recent')
        self.assertEqual(self.status('form4','attempted 3 pending 1 errors 1',60),'Check failed')
        self.assertEqual(self.status('form4-screen','checked',1021),'Overdue')
        self.assertEqual(self.status('form4-daily','checked',420),'Recent')

    def test_deferred_filing_is_still_monitored(self):
        msg = 'attempted 0 pending 1 errors 1'
        self.assertEqual(self.status('form4',msg,60),'Pending retry')
        self.assertEqual(self.status('form4',msg,421),'Overdue')

    def status(self,key,msg,age):
        stamp = '2026-12-17T16:00:00+00:00'
        return inspect(key,[stamp+' '+msg],parse_timestamp(stamp)+timedelta(seconds=age))['Status']

    def test_no_calls_is_success(self):
        self.assertEqual(self.status('attention','23 stories 0 calls',420),'Recent')
        self.assertEqual(self.status('attention','23 stories 0 calls',421),'Overdue')
        self.assertEqual(self.status('attention','TimeoutError',20),'Check failed')
        self.assertEqual(self.status('official','52 20',-1),'Clock mismatch')

    def test_quote_archive(self):
        row = dict(waiting=[],verified=[],pending=[],conflicts=['2026-12-17'])
        self.assertEqual(self.status('headline-quote',str(row),0),'Archive conflict')
        self.assertEqual(self.status('headline-quote','{}',0),'Check failed')
        self.assertEqual(inspect('afternoon',[],None)['Status'],'No record')
