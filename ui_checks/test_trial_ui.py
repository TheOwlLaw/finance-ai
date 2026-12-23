"""Run with a working Streamlit environment; never uses the production ledger."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'tests'))

from streamlit.testing.v1 import AppTest
from finance_ai.execution import PaperExecutionService,PaperRiskLimits
from finance_ai.paper_trial import ProspectivePaperTrial
from finance_ai.storage import Database
from test_paper_trial import Broker,Market,History,plan,NOW


class TrialUiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.directory=Path(self.temp.name)
        self.db=Database(self.directory/'test.sqlite3'); self.db.initialize()
        self.broker=Broker()
        executor=PaperExecutionService(self.db,self.broker,Market(self.broker),PaperRiskLimits(200,1000,1000),armed=True)
        self.trial=ProspectivePaperTrial(self.db,executor,History(self.broker),plan()); self.trial.arm(NOW)
        self.env=patch.dict(os.environ,{'FINANCE_AI_DB':str(self.db.path),'FINANCE_AI_RUNTIME_SESSION':str(self.directory/'absent.json')})
        self.env.start()
        self.no_broker=patch('finance_ai.providers.alpaca_paper.AlpacaPaperBroker._request',side_effect=AssertionError('UI must not call Alpaca'))
        self.calls=self.no_broker.start()
    def tearDown(self):
        self.no_broker.stop(); self.env.stop(); self.temp.cleanup()
    def app(self):
        app=AppTest.from_file(str(ROOT/'dashboard.py'),default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio[0].value, 'Control center')
        app.radio[0].set_value('Paper trial').run()
        self.assertFalse(app.exception)
        return app

    def test_default_controls_stop_only_after_confirmation(self):
        app = AppTest.from_file(str(ROOT/'dashboard.py'),default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio[0].value, 'Control center')
        self.assertTrue(next(b for b in app.button if b.label == 'Request stop').disabled)
        next(c for c in app.checkbox if c.label.startswith('End the trial')).check().run()
        next(b for b in app.button if b.label == 'Request stop').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.trial.state()['status'], 'stopping')
        self.calls.assert_not_called()

    def stop_button(self,app): return next(button for button in app.button if button.label=='Request trial stop')

    def test_elapsed_window_reason_survives_worker_cycle(self):
        self.broker.now=NOW.replace(minute=46)
        result=self.trial.run_once(self.broker.now)
        self.assertEqual(result['status'],'entry_window_elapsed')
        with patch('finance_ai.trial_ui.runtime_snapshot',return_value=dict(
                status='running',cycle=dict(prospective_trial=result))):
            app=self.app()
            self.assertTrue(any('window has closed' in w.value for w in app.warning))
            frame=next(t.value for t in app.dataframe if 'Checks' in t.value.columns)
            self.assertEqual(frame.iloc[0]['Checks'],1)
            self.assertIn('Rebalance due',frame.iloc[0]['Reason'])
        self.calls.assert_not_called()

    def test_source_timing_reads_local_ledger_without_broker_calls(self):
        app=self.app()
        app.radio[0].set_value('Source timing').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value,'Source timing')
        self.assertEqual(app.metric[0].value,'0')
        self.calls.assert_not_called()

    def test_corporate_filings_view_reads_local_evidence_without_broker_calls(self):
        from finance_ai.filing_research import SecFilingResearch
        from test_filing_research import policy, submissions, DOCUMENT, NOW as CAPTURE_TIME
        def fake_fetch(url, *_args, **_kwargs):
            return submissions() if url.endswith('.json') else DOCUMENT
        with patch('finance_ai.filing_research.time.sleep'):
            SecFilingResearch(self.db, self.directory/'filings', policy(), 'Test test@example.com',
                              fetch=fake_fetch, clock=lambda: CAPTURE_TIME).collect()
        app=self.app()
        app.radio[0].set_value('Corporate filings').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value,'Corporate filing research')
        self.assertEqual(app.metric[0].value,'1')
        self.assertIn('synthetic earnings report',app.text_area[0].value)
        self.calls.assert_not_called()

    def test_supporting_exhibit_and_statement_evidence_are_visible_without_broker_calls(self):
        from finance_ai.filing_research import SecFilingResearch
        from test_filing_research import policy, submissions, NOW as CAPTURE_TIME
        from test_filing_exhibits import BODY, RELEASE
        def fake_fetch(url, *_args, **_kwargs):
            if url.endswith('.json'): return submissions()
            return BODY if url.endswith('report.htm') else RELEASE
        with patch('finance_ai.filing_research.time.sleep'):
            SecFilingResearch(self.db, self.directory/'filings', policy(), 'Test test@example.com',
                              fetch=fake_fetch, clock=lambda: CAPTURE_TIME).collect()
        app=self.app(); app.radio[0].set_value('Corporate filings').run()
        self.assertFalse(app.exception)
        exhibit=next(area for area in app.text_area if area.label=='Captured exhibit text')
        self.assertIn('raises full-year revenue guidance',exhibit.value)
        self.assertTrue(any('not verified surprises or price predictions' in caption.value for caption in app.caption))
        self.assertEqual(app.dataframe[-1].value.iloc[0]['Statement direction'],'raised')
        self.calls.assert_not_called()

    def test_deal_review_shows_delay_without_broker(self):
        from datetime import timedelta
        item = dict(symbol='BA', dollars=1000000, evidence='Boeing signed a $1 million contract',
                    published=NOW-timedelta(hours=27), observed=NOW, sources=['https://www.whitehouse.gov/releases/test/'])
        with patch('finance_ai.trial_ui.read_deals', return_value=[item]):
            app = self.app()
        self.assertTrue(any('Delay 27.0 hours' in text.value for text in app.caption))
        self.calls.assert_not_called()


    def test_ownership_scorecard_weights_dates_and_excludes_duplicates(self):
        import sqlite3
        from finance_ai.headline_study import initialize, OWNERSHIP
        from finance_ai.tagged_news import archive_path, initialize_stories
        db = sqlite3.connect(archive_path(self.db.path))
        initialize_stories(db)
        initialize(db)
        for i,(session,excess,attempts) in enumerate([
                ('2026-12-14',.02,0), ('2026-12-14',.04,1), ('2026-12-15',-.03,0),
                ('2026-12-16',None,2), ('2026-12-17',None,0), ('duplicate',.99,0)]):
            db.execute("""INSERT INTO headline_calls(policy,article,cohort,session,excess,attempts)
                VALUES (?,?,'SEC 13D',?,?,?)""",(OWNERSHIP,str(i),session,excess,attempts))
        db.commit()
        db.close()
        app = self.app()
        frame = next(t.value for t in app.dataframe if 'Scored days' in t.value.columns)
        row = frame.iloc[0]
        self.assertEqual(row['Study'],'SEC ownership')
        self.assertEqual(list(row[['Recorded','Scored','Pending','Retry','Scored days','Beat SPY']]),[5,3,1,1,2,2])
        self.assertEqual(row['Daily mean'],'+0.00 pp')
        self.assertEqual(row['Mean excess'],'+1.00 pp')
        self.calls.assert_not_called()

    def test_watchlist_headline_reads_local_archive(self):
        from finance_ai.tagged_news import collect
        from unittest.mock import Mock
        market = Mock()
        market._get.return_value = dict(news=[dict(id=42,headline='Synthetic earnings release',
            symbols=['AMD'],url='https://example.org/news',source='fixture')])
        collect(market,{'AMD'},self.db.path)
        app = self.app()
        frame = next(table.value for table in app.dataframe if {'Headline','Symbols'}.issubset(table.value.columns))
        self.assertEqual(frame.iloc[0]['Symbols'],'AMD')
        self.assertEqual(frame.iloc[0]['Headline'],'Synthetic earnings release')
        self.calls.assert_not_called()

    def test_inventory_visible_without_broker(self):
        stamp = '2026-12-09T15:31:00Z'
        inventory = dict(status='observed',week='2026-12-04',released=stamp,first_seen=stamp,
                         checked=stamp,revised=False,change=2.361,seasonal=-1.812,deviation=4.173)
        inventory['study'] = dict(status='insufficient_evidence',measured=1,pending=[],skipped={'late':1},
                                  groups={'above':dict(n=1,correct=1,mean=-.002,gross_mean=0.,gross_correct=0,sign_changes=1),'below':dict(n=0,correct=0,mean=None)})
        inventory['study']['quotes'] = dict(measured=1,waiting=0,excluded=0,
                                             groups={'above':dict(n=1,mid=.001,cross=.0007)})
        runtime = dict(status='running',cycle=dict(inventory=inventory))
        with patch('finance_ai.trial_ui.runtime_snapshot',return_value=runtime):
            app = self.app()
            values = {m.label:m.value for m in app.metric}
            frame = next(t.value for t in app.dataframe if 'Inventory change' in t.value.columns)
            self.assertEqual(list(frame['Gap after DBC costs']),['-0.20 pp','Pending'])
            self.assertEqual(list(frame['Gross gap']),['+0.00 pp','Pending'])
            self.assertEqual(frame.iloc[0]['Correct before costs'],0)
            quotes = next(t.value for t in app.dataframe if 'Ask to bid gap' in t.value.columns)
            self.assertEqual(quotes.iloc[0]['Ask to bid gap'],'+0.070 pp')
        self.assertEqual(values['Difference from median'],'+4.173')
        self.calls.assert_not_called()

    def test_leadership_read_only_comparison(self):
        returns = dict(control=.03,SPY=.01,QQQ=.05,RSP=.02,mix=.035)
        row = dict(status='tracking',completed=1,total=63,through='2026-12-17',returns=returns,
                   drawdown=dict.fromkeys(returns,0))
        with patch('finance_ai.trial_ui.runtime_snapshot',return_value=dict(status='running',cycle=dict(leadership=row))):
            app = self.app()
            self.assertEqual(next(m.value for m in app.metric if m.label=='SPY and QQQ vs SPY'),'+2.00 pp')
            self.assertTrue(any('Maximum drawdown' in t.value.columns for t in app.dataframe))
        self.calls.assert_not_called()

    def test_pending_shadow_separate_from_fills(self):
        shadow = dict(status='recorded',day='2026-12-15',target='IEF',original='DBC',above50=0,
                      evaluation=dict(status='pending',day='2026-12-15',completed=0))
        shadow['options'] = dict(expiration='2027-01-15',results={
            'IEF':dict(put_iv=.07,call_iv=.06,skew_points=1.0),'DBC':dict(status='insufficient_quotes')})
        runtime = dict(status='running',cycle=dict(cross_market=shadow))
        with patch('finance_ai.trial_ui.runtime_snapshot',return_value=runtime):
            app = self.app()
            values = {m.label:m.value for m in app.metric}
            frame = next(t.value for t in app.dataframe if 'Put IV' in t.value.columns)
            self.assertEqual(list(frame['Difference']),['+1.00 pp','insufficient quotes'])
            shadow['sha'] = 'test'
            context = dict(original='DBC', positive=1, universe=8, first_change=2, flat=['DBC','IEF'],
                           overnight=dict(nights=180,changes={'IEF':2}),
                           changes=[dict(day='2026-08-10',alternative='IEF')],
                           rows={'DBC':dict(earlier=.2,recent=-.1,month=-.05,full=.08)})
            with patch('finance_ai.trial_ui.load_context',return_value=context):
                app.run()
                frame = next(t.value for t in app.dataframe if 'Full 126' in t.value.columns)
                self.assertEqual(frame.iloc[0]['Last 63'],'-10.00%')
                self.assertTrue(any('1 of 126 scenarios' in m.value for m in app.markdown))
                switches = next(t.value for t in app.dataframe if 'Session omitted' in t.value.columns)
                self.assertEqual(switches.iloc[0]['Alternative'],'IEF')
                self.assertFalse(app.exception)
                self.assertTrue(any('2 of 180 scenarios' in m.value for m in app.markdown))
                self.assertTrue(any('after 2 sessions' in m.value for m in app.markdown))
            with patch('finance_ai.trial_ui.load_context',side_effect=ValueError):
                app.run()
                self.assertTrue(any('Breakdown withheld' in m.value for m in app.warning))
            del shadow['sha']
            audit = dict(nonoverlapping=dict(count=0), pending=1, missing=0, invalid=[],
                         status='insufficient_evidence')
            with patch('finance_ai.trial_ui.evaluate_skew', return_value=audit):
                app.button(key='check_skew').click().run()
                self.assertTrue(any('Waiting for 20' in msg.value for msg in app.info))
        self.assertEqual(values['Risk-adjusted trend'],'IEF')
        self.assertEqual(values['Return difference'],'Awaiting fills')
        self.calls.assert_not_called()

    def test_unfilled_view_has_no_performance_claim_and_no_broker_calls(self):
        app=self.app()
        self.assertEqual(app.radio[0].value,'Paper trial')
        values={metric.label:metric.value for metric in app.metric}
        self.assertEqual(values['Selected asset'],'DBC')
        self.assertEqual(values['Return difference'],'Awaiting fills')
        self.assertEqual(values['Momentum value'],'$100.00 cash')
        self.calls.assert_not_called()

    def test_stop_requires_confirmation_and_only_updates_local_trial_state(self):
        app=self.app()
        self.stop_button(app).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.trial.state()['status'],'armed')
        self.assertTrue(any('confirmation checkbox' in error.value for error in app.error))
        app.checkbox(key='trial_stop_confirmation').check()
        self.stop_button(app).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.trial.state()['status'],'stopping')
        self.assertEqual(self.trial.state()['stop_reason'],'dashboard_stop_request')
        self.assertEqual(self.broker.submit_calls,0)
        self.calls.assert_not_called()

    def test_distribution_cache_follows_marks_and_rejects_changed_fills(self):
        from finance_ai.trial_distributions import refresh, cached_estimate, cache_path
        from finance_ai.trial_ledger import read_trial_snapshot
        self.trial.run_once(NOW)
        self.trial.run_once(NOW)
        with patch.object(self.trial.history, 'corporate_actions', create=True, return_value=[]) as actions:
            self.assertEqual(refresh(self.trial), 'provisional')
            self.assertEqual(refresh(self.trial), 'provisional')
            actions.assert_called_once()
        app = self.app()
        values = {metric.label:metric.value for metric in app.metric}
        self.assertEqual(values['Estimated difference with distributions'], '+0.00 pp')
        snapshot = read_trial_snapshot(self.db, self.trial.trial_id)
        snapshot['report']['excess_return'] = .02
        self.assertEqual(cached_estimate(self.db.path, snapshot)['spread'], .02)
        from datetime import timedelta
        from finance_ai.timeutils import utc_now
        with patch('finance_ai.trial_distributions.utc_now', return_value=utc_now()+timedelta(hours=2)):
            self.assertIsNone(cached_estimate(self.db.path, snapshot))
        snapshot['orders'][0]['filled_qty'] += .01
        self.assertIsNone(cached_estimate(self.db.path, snapshot))
        cache_path(self.db.path).write_text('{', encoding='utf8')
        rerun = app.run()
        self.assertFalse(rerun.exception)
        self.assertTrue(rerun.get('vega_lite_chart'))
        self.assertNotIn('Estimated difference with distributions', [m.label for m in rerun.metric])
        self.assertIsNone(cached_estimate(self.db.path, snapshot))
        self.calls.assert_not_called()

    def test_cross_session_move_separated_from_shared_period(self):
        from datetime import timedelta
        self.broker.timeout_after_submit=True
        with self.assertRaises(TimeoutError):
            self.trial.run_once(NOW)
        self.broker.now=NOW+timedelta(days=1)
        self.broker.price=110
        self.trial.run_once(self.broker.now)
        self.trial.run_once(self.broker.now)
        app=self.app()
        self.assertTrue(any('Entry spanned' in w.value for w in app.warning))
        values={m.label:m.value for m in app.metric}
        self.assertEqual(values['Difference over shared period'],'Awaiting next valuation')
        self.assertEqual(values['Difference at first shared valuation'],'+9.99 pp')
        self.broker.now+=timedelta(minutes=1)
        self.trial.run_once(self.broker.now)
        from finance_ai.trial_ui import load_trial
        load_trial.clear()
        app.run()
        self.assertFalse(app.exception)
        values={m.label:m.value for m in app.metric}
        self.assertEqual(values['Return difference'],'+9.99 pp')
        self.assertEqual(values['Difference over shared period'],'+0.00 pp')
        self.calls.assert_not_called()

    def test_valued_positions_render_orders_returns_and_chart(self):
        self.trial.run_once(NOW); self.trial.run_once(NOW)
        app=self.app()
        values={metric.label:metric.value for metric in app.metric}
        frame = next(t.value for t in app.dataframe if 'vs midpoint (bp)' in t.value.columns)
        self.assertEqual(list(frame['vs midpoint (bp)']),[0.,0.])
        self.assertEqual(values['Momentum value'],'$99.90')
        self.assertEqual(values['Return difference'],'+0.00 pp')
        self.assertNotIn('Difference over shared period',values)
        self.assertEqual(values['Time between entry fills'],'0.0 s')
        self.assertEqual(values['Difference since first valuation'],'Awaiting next valuation')
        self.assertGreaterEqual(len(app.dataframe),2)
        self.assertTrue(app.get('vega_lite_chart'))
        self.calls.assert_not_called()


if __name__=='__main__': unittest.main()
