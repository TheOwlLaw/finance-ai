from unittest import TestCase
from datetime import timedelta
from finance_ai.research_health import inspect,parse_timestamp


class HealthTests(TestCase):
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
