from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from finance_ai.news_latency import audit, summarize
from finance_ai.tagged_news import save_page
from finance_ai.timeutils import parse_timestamp
import json

NOW = parse_timestamp('2026-12-17T12:00:00Z')


class LatencyTests(TestCase):
    def test_no_future_poll_or_incomplete_batch_attribution(self):
        minute = timedelta(minutes=1)
        a,b,c,d = [NOW+i*minute for i in (15,31,32,33)]
        receipts = {NOW:(1,0),a:(1,1),b:(1,3),c:(2,1),d:(1,2)}
        groups = summarize(receipts,[(a,NOW),(b,a),(b,a+minute/2),(b,c),(c,NOW),(d,None)])
        self.assertEqual(groups['Within 15 minutes']['timely'],1)
        self.assertEqual(groups['Over 15 minutes'],dict(total=3,timely=0,late=2,invalid=1,inside_gap=1))
        self.assertEqual(groups['Unmatched or initial']['total'],2)

    def test_first_version_only_and_rotated_logs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            database = root/'test'
            (root/'logs').mkdir()
            def poll(name,t,n):
                (root/'logs'/name).write_text(json.dumps(dict(tagged_news=dict(
                    status='ok',observed=t.isoformat(),new=n)))+'\n{"tagged_news":')
            poll('goal-paper-z.log',NOW-timedelta(minutes=20),0)
            poll('goal-paper-a.log',NOW,1)
            row=dict(id=1,headline='First',symbols=['A'],url='https://example.org',
                     created_at=(NOW-timedelta(minutes=17)).isoformat())
            save_page([row,dict(row,id='statement-1')],NOW,{'A'},database,None)
            save_page([dict(row,headline='Edit')],NOW+timedelta(minutes=2),{'A'},database,None)
            result=audit(root,database)
            self.assertEqual(sum(r['total'] for r in result.values()),1)
            self.assertEqual(result['Over 15 minutes']['inside_gap'],1)

    def test_service_log_names_and_deadline_coverage(self):
        from analysis.tagged_polling import classify
        from finance_ai.news_latency import polls
        minute = timedelta(minutes=1)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"logs").mkdir()
            rows = [dict(tagged_news=dict(status="ok",new=0,seen=int(i!=7),
                    observed=(NOW+i*minute).isoformat())) for i in (0,7,15)]
            (root/"logs"/"serve-current.log").write_text("\n".join(map(json.dumps,rows)))
            times = sorted(polls(root,nonempty=True))
            self.assertEqual(times,[NOW,NOW+15*minute])
            self.assertEqual(classify(NOW,NOW+15*minute,times,15),"timely")
            self.assertEqual(classify(NOW,NOW+16*minute,times,15),"partial")
            self.assertEqual(classify(NOW,NOW+16*minute,sorted(polls(root)),15),"full")
            self.assertEqual(classify(NOW-20*minute,NOW,times,15),"before_logs")
            self.assertEqual(classify(NOW+16*minute,NOW+40*minute,times,15),"no_poll")
