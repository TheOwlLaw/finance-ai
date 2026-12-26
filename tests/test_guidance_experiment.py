from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from finance_ai.filing_research import parse_submissions
from finance_ai.guidance_backtest import prepare_signals, event_outcome, summarize_events, simulate_guidance_tilt
from finance_ai.guidance_experiment import validate_plan, evaluate, cache_calendar, cache_prices, execute_study
from finance_ai.sec_filing_history import HistoricalFilingFetch
from test_filing_research import submissions, ISSUER, NOW


def plan():
    return json.loads((Path(__file__).resolve().parents[1]/'config'/'guidance_experiment_v1.json').read_text())


def days():
    # Explicit synthetic calendar; the engine receives calendar truth rather than inferring it from price bars.
    return [(date(2024,1,2)+timedelta(days=index)).isoformat() for index in range(60)
            if (date(2024,1,2)+timedelta(days=index)).weekday()<5]


def filing(accession='0000104169-24-000001', filed='2024-01-03', symbol='WMT'):
    return {'accession':accession,'filed_on':filed,'symbol':symbol,'cik':'0000104169','form':'8-K','items':['2.02'],
            'exhibits':[{'parser_version':'explicit-guidance-statements-v1','content_hash':'b'*64}],
            'guidance_summary':{'captured_wording':'raised','statement_matches':2},
            'document_url':'https://example.com/filing','content_hash':'a'*64}


class GuidanceSignalTests(unittest.TestCase):
    def test_declared_plan_is_supported(self): validate_plan(plan())

    def test_entry_waits_full_session_and_duplicate_events_are_suppressed(self):
        p=plan(); d=days()
        rows=[filing(),filing('0000104169-24-000002','2024-01-04')]
        result=prepare_signals(rows,p,d)
        first=result['signals'][0]
        self.assertEqual(first['entry_session'],'2024-01-05')
        self.assertEqual(first['primary_exit_session'],'2024-01-11')
        self.assertEqual(len(result['signals']),1)
        self.assertEqual(result['selection_counts']['issuer_cooldown'],1)

    def test_missing_evidence_amendments_mixed_wording_and_outside_universe_are_excluded(self):
        p=plan(); a=filing(); b=filing('b'); b['form']='8-K/A'
        c=filing('c'); c['guidance_summary']['captured_wording']='mixed'
        e=filing('e',symbol='OTHER')
        result=prepare_signals([a,b,c,e],p,days(),[a['accession']])
        self.assertEqual(result['signals'],[])
        self.assertEqual(result['selection_counts']['incomplete_filing_evidence'],1)
        self.assertEqual(result['selection_counts']['outside_declared_universe'],1)

    def test_parser_version_cannot_silently_change(self):
        row=filing(); row['exhibits'][0]['parser_version']='new-model'
        with self.assertRaises(ValueError): prepare_signals([row],plan(),days())

    def test_historical_fixed_dates_do_not_depend_on_today_lookback(self):
        rows=parse_submissions(submissions(filingDate=['2024-01-05']),ISSUER,NOW,1,['2024-01-01','2024-01-31'])
        self.assertEqual(len(rows),1)
        self.assertEqual(parse_submissions(submissions(),ISSUER,NOW,1,['2024-01-01','2024-01-31']),[])


class GuidanceReturnTests(unittest.TestCase):
    def setUp(self):
        self.p=plan(); self.d=days()
        self.prices={'SPY':{day:{'o':100.,'c':100.} for day in self.d},
                     'WMT':{day:{'o':10.,'c':10.} for day in self.d}}
        self.signal=prepare_signals([filing()],self.p,self.d)['signals'][0]

    def test_matched_endpoints_and_both_trade_costs(self):
        self.prices['WMT'][self.signal['primary_exit_session']]['c']=11
        row=event_outcome(self.signal,self.prices['WMT'],self.prices['SPY'],10)
        self.assertAlmostEqual(row['net_return'],11*.999/(10*1.001)-1)
        self.assertEqual(row['benchmark_return'],0)
        self.assertLess(event_outcome(self.signal,self.prices['WMT'],self.prices['SPY'],30)['net_return'],row['net_return'])

    def test_missing_endpoint_is_not_replaced_by_a_later_bar(self):
        del self.prices['WMT'][self.signal['primary_exit_session']]
        row=event_outcome(self.signal,self.prices['WMT'],self.prices['SPY'],10)
        self.assertEqual(row['status'],'missing_security_prices')
        self.assertEqual(summarize_events([row])['missing_price_penalized_mean_excess'],-1)

    def test_flat_prices_charge_initial_final_and_all_four_rotation_legs(self):
        result=simulate_guidance_tilt([self.signal],self.prices,self.d,self.p,10)
        r=.001; initial=self.p['portfolio']['initial_cash']; funding=initial/(1+r)*.2
        expected=(initial/(1+r)-funding+funding*((1-r)/(1+r))**2)*(1-r)
        self.assertAlmostEqual(result['equity_curve'][-1]['equity'],expected,places=6)
        self.assertEqual(len(result['fills']),6)
        self.assertEqual(result['benchmark_performance']['total_return'],0)
        self.assertLess(result['excess_return'],0)

    def test_no_events_preserves_core_exposure_with_only_declared_costs(self):
        result=simulate_guidance_tilt([],self.prices,self.d,self.p,10)
        self.assertAlmostEqual(result['performance']['total_return'],.999/1.001-1)
        self.assertEqual(len(result['fills']),2)

    def test_entry_funding_uses_prior_close_not_same_day_future_close(self):
        entry=self.signal['entry_session']; prior=self.d[self.d.index(entry)-1]
        self.prices['SPY'][prior]['c']=150
        self.prices['SPY'][entry]['c']=1000
        result=simulate_guidance_tilt([self.signal],self.prices,self.d,self.p,0)
        stock=next(fill for fill in result['fills'] if fill['symbol']=='WMT' and fill['side']=='buy')
        self.assertAlmostEqual(stock['quantity']*stock['price'],100000*1.5*.2)

    def test_missing_held_close_fails_portfolio_valuation(self):
        entry_index=self.d.index(self.signal['entry_session'])
        del self.prices['WMT'][self.d[entry_index+1]]
        with self.assertRaises(ValueError): simulate_guidance_tilt([self.signal],self.prices,self.d,self.p,10)

    def test_calendar_gap_in_benchmark_blocks_the_whole_evaluation(self):
        del self.prices['SPY'][self.d[3]]
        with self.assertRaises(ValueError): evaluate(self.p,{'signals':[self.signal]},self.prices,self.d,True,{}, {})

    def test_incomplete_corpus_cannot_pass_even_if_stock_prices_rise(self):
        for day in self.d: self.prices['WMT'][day]['c']=50
        result=evaluate(self.p,{'signals':[self.signal]},self.prices,self.d,False,{'status':'partial'}, {})
        self.assertEqual(result['decision'],'rejected')
        self.assertIn('declared filing/exhibit corpus is incomplete',result['rejection_reasons'])
        self.assertEqual(set(result['scenarios']),{'10','30'})


class HistoricalMetadataTests(unittest.TestCase):
    def setUp(self): self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()

    def root_payload(self,files):
        root=json.loads(submissions(filingDate=['2026-12-14'])); root['filings']['files']=files
        return root

    def test_archive_columns_are_assembled_with_raw_provenance_and_cached(self):
        info={'name':'CIK0000000123-submissions-001.json','filingFrom':'2024-01-01','filingTo':'2024-12-31'}
        root=self.root_payload([info]); old=json.loads(submissions(filingDate=['2024-06-01'],accessionNumber=['0000000123-24-000001']))['filings']['recent']
        calls=[]
        def fetch(url,*_a,**_kw): calls.append(url); return json.dumps(old if '-submissions-' in url else root).encode()
        loader=HistoricalFilingFetch(self.root,['2024-01-01','2024-12-31'],5,fetch=fetch)
        with patch('finance_ai.sec_filing_history.time.sleep'):
            loaded=json.loads(loader('https://data.sec.gov/submissions/CIK0000000123.json','Test test@example.com'))
            loader('https://data.sec.gov/submissions/CIK0000000123.json','Test test@example.com')
        self.assertEqual(len(calls),2)
        self.assertEqual(len(loaded['_research_metadata_sources']),2)
        rows=parse_submissions(json.dumps(loaded).encode(),ISSUER,NOW,1,['2024-01-01','2024-12-31'])
        self.assertEqual(rows[0]['filed_on'],'2024-06-01')

    def test_many_history_files_use_bounded_form_filtered_index(self):
        files=[{'name':f'CIK0000000123-submissions-{i:03}.json','filingFrom':'2024-01-01','filingTo':'2024-12-31'} for i in range(1,7)]
        root=self.root_payload(files)
        hit={'_id':'0000000123-24-000002:report.htm','_source':{'ciks':['0000000123'],'file_type':'8-K','file_date':'2024-06-02','adsh':'0000000123-24-000002','items':['2.02','9.01']}}
        calls=[]
        def fetch(url,*_a,**_kw):
            calls.append(url)
            return json.dumps({'hits':{'total':{'value':1,'relation':'eq'},'hits':[hit]}} if 'efts.sec.gov' in url else root).encode()
        with patch('finance_ai.sec_filing_history.time.sleep'):
            loaded=json.loads(HistoricalFilingFetch(self.root,['2024-01-01','2024-12-31'],5,fetch=fetch)(
                'https://data.sec.gov/submissions/CIK0000000123.json','Test test@example.com'))
        self.assertEqual(loaded['_research_history_method'],'form_filtered_sec_search')
        self.assertEqual(len(calls),2)

    def test_unsafe_history_filename_and_cache_corruption_are_rejected(self):
        info={'name':'../../evil.json','filingFrom':'2024-01-01','filingTo':'2024-12-31'}
        loader=HistoricalFilingFetch(self.root,['2024-01-01','2024-12-31'],5,fetch=lambda *_a,**_kw:json.dumps(self.root_payload([info])).encode())
        with self.assertRaises(ValueError): loader('https://data.sec.gov/submissions/CIK0000000123.json','Test test@example.com')
        for body in self.root.glob('*.body'): body.write_bytes(b'corrupt')
        with self.assertRaises(ValueError): loader('https://data.sec.gov/submissions/CIK0000000123.json','Test test@example.com')

    def test_price_cache_preserves_feed_and_adjustment_identity(self):
        class Market:
            feed='sip'
            def daily_bars(self,*_args): return [{'t':'2024-01-02T05:00:00Z','o':100,'c':100}]
        p=plan(); prices_dir=self.root/'prices'
        values,errors=cache_prices(prices_dir,p,Market(),lambda _row:None)
        self.assertFalse(errors)
        path=prices_dir/'WMT.json'; saved=json.loads(path.read_text()); saved['adjustment']='raw'; path.write_text(json.dumps(saved))
        values,errors=cache_prices(prices_dir,p,Market(),lambda _row:None)
        self.assertIn('WMT',errors)
        self.assertEqual(values['WMT'],{})

    def test_whole_study_retains_declaration_and_reuses_prices_without_broker_writes(self):
        class Market:
            feed='sip'
            def __init__(self): self.calls=0
            def daily_bars(self,*_args):
                self.calls+=1
                return [{'t':day+'T05:00:00Z','o':100,'c':100} for day in days()]
        p=plan(); config=self.root/'plan.json'; config.write_text(json.dumps(p))
        output=self.root/'study'; market=Market()
        report={'status':'ok','errors':[],'issuers_ok':7,'discovered':1}
        with patch('finance_ai.guidance_experiment.collect_corpus',return_value=([filing()],report,True,set())), \
             patch('finance_ai.providers.alpaca_paper.AlpacaPaperBroker._request',side_effect=AssertionError('study must not submit broker requests')):
            first=execute_study(config,output,'Test test@example.com',market,
                                lambda *_a:[{'date':day} for day in days()],lambda _row:None)
            declaration=(output/'declaration.json').read_bytes()
            second=execute_study(config,output,'Test test@example.com',market,
                                 lambda *_a: (_ for _ in ()).throw(AssertionError('calendar should be cached')),lambda _row:None)
        self.assertEqual(first['decision'],'rejected')
        self.assertEqual(market.calls,8)
        self.assertFalse(first['selection']['prior_price_artifacts_present'])
        self.assertTrue(second['selection']['prior_price_artifacts_present'])
        self.assertEqual((output/'declaration.json').read_bytes(),declaration)
        self.assertTrue((output/'report.md').exists())


if __name__=='__main__': unittest.main()
