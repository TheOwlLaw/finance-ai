from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from finance_ai.providers.sec_insiders import parse_quarter, sample_accession, SecInsiderArchive
from finance_ai.insider_experiment import evaluate_disclosure, summarize, validate_policy

ACCESSION='0001234567-26-000001'


def policy():
    return json.loads((Path(__file__).resolve().parents[1]/'config'/'insider_experiment_v1.json').read_text())


def archive_bytes(sub_changes=None, trans_changes=None, owner_changes=None, footnote=''):
    sub={'ACCESSION_NUMBER':ACCESSION,'FILING_DATE':'09-DEC-2026','DOCUMENT_TYPE':'4',
         'ISSUERCIK':'123','ISSUERNAME':'Example','ISSUERTRADINGSYMBOL':'ABC','AFF10B5ONE':'0','REMARKS':''}
    trans={'ACCESSION_NUMBER':ACCESSION,'NONDERIV_TRANS_SK':'1','SECURITY_TITLE':'Common Stock',
           'TRANS_DATE':'08-DEC-2026','TRANS_FORM_TYPE':'4','TRANS_CODE':'P','TRANS_SHARES':'10000',
           'TRANS_PRICEPERSHARE':'50','TRANS_ACQUIRED_DISP_CD':'A','DIRECT_INDIRECT_OWNERSHIP':'D',
           'EQUITY_SWAP_INVOLVED':'0'}
    owner={'ACCESSION_NUMBER':ACCESSION,'RPTOWNERCIK':'999','RPTOWNER_RELATIONSHIP':'DIRECTOR'}
    sub.update(sub_changes or {}); trans.update(trans_changes or {}); owner.update(owner_changes or {})
    foot={'ACCESSION_NUMBER':ACCESSION,'FOOTNOTE_ID':'F1','FOOTNOTE_TXT':footnote}
    stream=io.BytesIO()
    with ZipFile(stream,'w') as archive:
        for name,row in (('SUBMISSION',sub),('NONDERIV_TRANS',trans),('REPORTINGOWNER',owner),('FOOTNOTES',foot)):
            text=io.StringIO(newline='')
            writer=csv.DictWriter(text,fieldnames=list(row),delimiter='\t')
            writer.writeheader(); writer.writerow(row)
            archive.writestr(name+'.tsv',text.getvalue())
    return stream.getvalue()


def price(day,open_price,close=None):
    return {'t':day+'T05:00:00Z','o':open_price,'c':open_price if close is None else close}


def signal():
    return {'accession':ACCESSION,'symbol':'ABC','issuer_cik':'123','filing_date':'2026-12-04',
            'purchase_notional_usd':'500000'}


class InsiderParserTests(unittest.TestCase):
    def parse(self,**kwargs):
        p=policy(); p['sample_hash_modulus']=1
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'quarter.zip'; path.write_bytes(archive_bytes(**kwargs))
            return parse_quarter(path,p)

    def test_original_direct_officer_purchase_is_normalized(self):
        result=self.parse()
        self.assertEqual(len(result['signals']),1)
        value=result['signals'][0]
        self.assertEqual(value['purchase_notional_usd'],'500000')
        self.assertEqual(value['filing_date'],'2026-12-09')
        self.assertEqual(value['issuer_cik'],'123')
        self.assertEqual(value['plan_flag'],'reported_false')
        self.assertIn('acceptance timestamp absent',value['availability_basis'])

    def test_awards_sales_indirect_and_swaps_are_excluded(self):
        for changes in ({'TRANS_CODE':'A'},{'TRANS_ACQUIRED_DISP_CD':'D'},
                        {'DIRECT_INDIRECT_OWNERSHIP':'I'},{'EQUITY_SWAP_INVOLVED':'1'},
                        {'SECURITY_TITLE':'Stock Option'},{'TRANS_FORM_TYPE':'5'}):
            with self.subTest(changes=changes):
                self.assertFalse(self.parse(trans_changes=changes)['signals'])

    def test_plan_unknown_and_amendments_are_not_new_candidates(self):
        for changes in ({'AFF10B5ONE':'1'},{'AFF10B5ONE':''},{'DOCUMENT_TYPE':'4/A'}):
            self.assertFalse(self.parse(sub_changes=changes)['signals'])

    def test_price_notional_and_disclosure_delay_limits(self):
        for changes in ({'TRANS_PRICEPERSHARE':'NaN'},{'TRANS_PRICEPERSHARE':'-50'},
                        {'TRANS_SHARES':'9999'},{'TRANS_DATE':'10-DEC-2026'},
                        {'TRANS_DATE':'01-DEC-2026'}):
            self.assertFalse(self.parse(trans_changes=changes)['signals'])

    def test_private_and_plan_footnotes_are_retained_as_rejection_reasons(self):
        for note in ('A private placement was completed.','Transaction under Rule 10b5-1 plan.'):
            result=self.parse(footnote=note)
            self.assertFalse(result['signals'])
            self.assertEqual(result['coverage']['private_or_plan_footnote'],1)

    def test_large_shareholder_without_officer_or_director_is_excluded(self):
        self.assertFalse(self.parse(owner_changes={'RPTOWNER_RELATIONSHIP':'TENPERCENTOWNER'})['signals'])

    def test_accession_sample_is_deterministic_and_bounded(self):
        first=sample_accession(ACCESSION,'seed',8,0)
        self.assertEqual(first,sample_accession(ACCESSION,'seed',8,0))
        self.assertEqual(sum(sample_accession(ACCESSION,'seed',8,i) for i in range(8)),1)
        with self.assertRaises(ValueError):
            sample_accession(ACCESSION,'seed',0,0)

    def test_archive_uses_published_urls_and_checks_cached_hash(self):
        index=b'<a href="/files/structureddata/data/insider-transactions-data-sets/2023q1_form345.zip">old</a>'
        with tempfile.TemporaryDirectory() as directory:
            archive=SecInsiderArchive('Example contact@example.com',Path(directory))
            with patch('finance_ai.providers.sec_insiders.fetch_bytes',side_effect=[index,archive_bytes()]) as fetch:
                path=archive.fetch_quarter('2023q1')
                self.assertIn('/structureddata/',fetch.call_args.args[0])
                self.assertEqual(archive.fetch_quarter('2023q1'),path)
                self.assertEqual(fetch.call_count,2)
            with patch('finance_ai.providers.sec_insiders.fetch_bytes',side_effect=AssertionError('network not allowed')):
                offline=SecInsiderArchive('Example contact@example.com',Path(directory))
                self.assertEqual(offline.fetch_quarter('2023q1'),path)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):
                archive.fetch_quarter('2023q1')


class InsiderEvaluationTests(unittest.TestCase):
    def test_filing_day_and_weekend_are_not_entry_prices(self):
        benchmark=[price('2026-12-04',100,900),price('2026-12-07',100,101),price('2026-12-08',101,102)]
        security=[price('2026-12-04',1,999),price('2026-12-07',50,55),price('2026-12-08',55,60)]
        result=evaluate_disclosure(signal(),security,benchmark,2,10,'2026-12-12')
        self.assertEqual(result['entry_session'],'2026-12-07')
        self.assertEqual(result['exit_session'],'2026-12-08')
        self.assertAlmostEqual(result['net_return'],60*.999/(50*1.001)-1)
        self.assertAlmostEqual(result['benchmark_return'],.02)

    def test_missing_endpoint_is_not_replaced_by_later_price(self):
        benchmark=[price('2026-12-07',100),price('2026-12-08',101)]
        result=evaluate_disclosure(signal(),[price('2026-12-09',500)],benchmark,2,10,'2026-12-12')
        self.assertEqual(result['status'],'missing_security_prices')
        self.assertIsNone(result['net_return'])

    def test_immature_event_stays_unscored(self):
        result=evaluate_disclosure(signal(),[],[price('2026-12-07',100)],20,10,'2026-12-12')
        self.assertEqual(result['status'],'not_mature')
        self.assertIsNone(result['excess_return'])

    def test_missing_prices_are_penalized_in_gate_not_silently_dropped(self):
        rows=[{'status':'evaluated','issuer_cik':'1','net_return':.5,'excess_return':.4,'benchmark_return':.1},
              {'status':'missing_security_prices','issuer_cik':'2','net_return':None,'excess_return':None,'benchmark_return':.1}]
        p=policy()['eligibility']; p['minimum_evaluated_events_each_period']=1
        summary=summarize(rows,p)
        self.assertAlmostEqual(summary['mean_net_excess_return'],.4)
        self.assertAlmostEqual(summary['worst_case_mean_excess_return'],-.35)
        self.assertFalse(summary['passed_event_study_gate'])
        self.assertIn('insufficient price coverage',summary['rejection_reasons'])

    def test_equal_price_moves_lose_to_passive_control_after_costs(self):
        prices=[price('2026-12-07',100,101),price('2026-12-08',101,102)]
        result=evaluate_disclosure(signal(),prices,prices,2,10,'2026-12-12')
        self.assertLess(result['excess_return'],0)

    def test_invalid_policy_and_duplicate_prices_fail(self):
        p=policy(); p['historical_holdout_filing_dates'][0]='2023-02-01'
        with self.assertRaises(ValueError):
            validate_policy(p)
        b=[price('2026-12-07',100)]*2
        with self.assertRaises(ValueError):
            evaluate_disclosure(signal(),b,b,2,10,'2026-12-12')


if __name__=='__main__':
    unittest.main()
