from datetime import timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from finance_ai.filing_exhibits import guidance_statements, select_exhibit_links, summarize_guidance
from finance_ai.filing_research import FilingText, SecFilingResearch, read_filing_research
from finance_ai.storage import Database
from test_filing_research import NOW, DOCUMENT, policy, submissions

URL = 'https://www.sec.gov/Archives/edgar/data/123/000000012326000001/report.htm'
BODY = DOCUMENT.replace(b'</body>', b'<a href="release.htm">Press Release</a><a href="presentation.htm">Financial Presentation</a></body>')
RELEASE = b'<html><body><h1>Example Company raises full-year revenue guidance</h1><p>Our fiscal 2027 outlook incorporates the recently completed quarter and planned operations. This is a synthetic press release only.</p></body></html>'


class GuidanceStatementTests(unittest.TestCase):
    def test_explicit_revision_and_exact_evidence_offsets(self):
        text = 'Example raises full-year revenue guidance to $20 billion. The company reports results.'
        claim = guidance_statements(text)[0]
        self.assertEqual(claim['statement_direction'], 'raised')
        self.assertIsNone(claim['return_direction'])
        self.assertEqual(text[claim['evidence_start']:claim['evidence_end']], claim['evidence'])
        self.assertEqual(text[claim['match_start']:claim['match_end']], 'raises full-year revenue guidance')

    def test_lowered_reaffirmed_and_passive_statements(self):
        for text, expected in (('Company lowered its outlook.', 'lowered'), ('Company reaffirmed its guidance.', 'reaffirmed'),
                               ('Revenue guidance has been raised to a new range.', 'raised'), ('Outlook was maintained.', 'reaffirmed')):
            with self.subTest(text=text):
                self.assertEqual(guidance_statements(text)[0]['statement_direction'], expected)

    def test_negation_and_hypothetical_statements_do_not_become_changes(self):
        for text in ('Company has not raised guidance.', 'If the company raised its outlook, returns could differ.',
                     'We expect raised revenue guidance next year.', 'The company may raise guidance.',
                     'Management plans increased revenue guidance.', 'Outlook was not raised.'):
            with self.subTest(text=text):
                self.assertEqual(guidance_statements(text), [])

    def test_other_objects_and_prior_result_comparisons_are_not_guidance_revisions(self):
        for text in ('Company increased revenues above guidance.', 'Company raises its dividend while maintaining guidance.',
                     'An analyst raises a price target based on guidance.', 'Company increased revenue compared to previous guidance.'):
            with self.subTest(text=text):
                self.assertEqual(guidance_statements(text), [])

    def test_no_implicit_or_numeric_surprise_is_invented(self):
        self.assertEqual(guidance_statements('Outlook: revenues of $50–52 billion, previously $48–50 billion. EPS $5.20.'), [])
        self.assertEqual(guidance_statements('Management expects growth next quarter and a positive earnings surprise.'), [])

    def test_historical_growth_before_an_outlook_heading_is_not_a_revision(self):
        text='Diluted earnings per share increased 16% Business Outlook The company will provide forward-looking guidance on its conference call.'
        self.assertEqual(guidance_statements(text),[])
        legacy=guidance_statements(text,version='explicit-guidance-statements-v1')
        self.assertEqual(legacy[0]['statement_direction'],'raised')
        self.assertEqual(legacy[0]['parser_version'],'explicit-guidance-statements-v1')

    def test_block_headings_do_not_join_separate_clauses_in_v2_text(self):
        parser=FilingText(); parser.feed('<p>The company increased earnings.</p><h2>Business Outlook</h2><p>Management will discuss projections.</p>')
        text=parser.text(preserve_blocks=True)
        self.assertIn('earnings.\nBusiness Outlook\n',text)
        self.assertEqual(guidance_statements(text),[])

    def test_raising_guidance_by_a_percentage_still_matches(self):
        claims=guidance_statements('Company raises its revenue guidance by 5%.')
        self.assertEqual(claims[0]['statement_direction'],'raised')
        self.assertEqual(claims[0]['parser_version'],'explicit-guidance-statements-v2')

    def test_repeated_wording_is_one_filing_and_mixed_directions_are_not_collapsed(self):
        raised = guidance_statements('Company raises revenue guidance.')
        summary = summarize_guidance([{'guidance_statements':raised},{'guidance_statements':raised}])
        self.assertEqual(summary['event_unit'],'filing_accession')
        self.assertEqual(summary['captured_wording'],'raised')
        self.assertEqual(summary['statement_matches'],2)
        mixed = summarize_guidance([{'guidance_statements':raised+guidance_statements('Company lowers EPS guidance.')}])
        self.assertEqual(mixed['captured_wording'],'mixed')
        self.assertIsNone(mixed['return_direction'])


class ExhibitDiscoveryTests(unittest.TestCase):
    def test_fragmented_and_duplicate_labels_have_one_url(self):
        html = b'<a href="release.htm">Press Release, dated</a><a href="release.htm">November 17</a><a href="cfo.htm">CFO Commentary</a>'
        result = select_exhibit_links(html, URL, 3)
        self.assertEqual(len(result['selected']), 2)
        self.assertEqual(result['selected'][0]['document_url'], URL.rsplit('/',1)[0]+'/release.htm')

    def test_external_cross_filing_paths_and_pdf_are_not_followed(self):
        hrefs = ['https://evil.example/release.htm', '../release.htm', '//evil.example/release.htm',
                 'release.htm?token=example', 'release.pdf', 'file%2f.htm', 'javascript:alert(1)',
                 '/Archives/edgar/data/456/000000045626000001/release.htm']
        html = ''.join(f'<a href="{href}">Press Release</a>' for href in hrefs).encode()
        result = select_exhibit_links(html, URL, 3)
        self.assertEqual(result['selected'], [])
        self.assertEqual(len(result['rejected']), len(hrefs))

    def test_per_filing_limit_is_explicit(self):
        html = b'<a href="a.htm">99.1</a><a href="b.htm">99.2</a>'
        result = select_exhibit_links(html, URL, 1)
        self.assertEqual(len(result['selected']), 1)
        self.assertEqual(result['deferred'], 1)


class ExhibitCaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        self.db = Database(self.root/'test.sqlite3'); self.calls=[]; self.current=NOW
    def tearDown(self): self.temp.cleanup()
    def fetch(self, url, *_args, **_kwargs):
        self.calls.append(url)
        if url.endswith('.json'): return submissions()
        return BODY if url.endswith('report.htm') else RELEASE
    def collector(self, config=None, fetch=None):
        return SecFilingResearch(self.db, self.root/'cache', config or policy(), 'Test test@example.com',
                                fetch=fetch or self.fetch, clock=lambda:self.current)

    def test_capture_time_and_features_are_separate_from_parent_and_idempotent(self):
        config=policy(); config['max_exhibits_per_scan']=1
        with patch('finance_ai.filing_research.time.sleep'):
            first = self.collector(config).collect()
            self.current += timedelta(minutes=15)
            second = self.collector(config).collect()
            third = self.collector(config).collect()
        self.assertEqual(first['exhibits_captured'], 1)
        self.assertEqual(first['exhibits_deferred'], 1)
        self.assertEqual(first['status'], 'backfill_pending')
        self.assertEqual(second['exhibits_captured'], 1)
        self.assertEqual(third['exhibits_captured'], 0)
        parent = read_filing_research(self.db.path)['documents'][0]
        self.assertEqual(parent['content_observed_at'], NOW.isoformat())
        exhibits = {row['label']:row for row in parent['exhibits']}
        self.assertEqual(exhibits['Financial Presentation']['content_observed_at'], self.current.isoformat())
        self.assertEqual(exhibits['Press Release']['content_observed_at'], NOW.isoformat())
        self.assertEqual(exhibits['Press Release']['guidance_statements'][0]['statement_direction'], 'raised')
        self.assertEqual(len([url for url in self.calls if url.endswith('release.htm')]), 1)

    def test_unavailable_exhibit_is_visible_not_an_empty_success(self):
        def fetch(url, *_args, **_kwargs):
            if url.endswith('release.htm'): raise TimeoutError('fixture outage')
            return self.fetch(url)
        with patch('finance_ai.filing_research.time.sleep'):
            result = self.collector(fetch=fetch).collect()
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['errors'][0]['stage'], 'exhibit')
        self.assertEqual(result['exhibits_captured'], 1)

    def test_access_denial_page_is_not_archived_as_financial_evidence(self):
        def fetch(url, *_args, **_kwargs):
            return b'<html>Access Denied. Your request originates from an undeclared automated tool.'+b'x'*150 if url.endswith('release.htm') else self.fetch(url)
        with patch('finance_ai.filing_research.time.sleep'):
            result = self.collector(fetch=fetch).collect()
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(read_filing_research(self.db.path)['documents'][0]['exhibits']), 1)

    def test_old_or_outside_watchlist_parent_is_not_used_for_exhibit_backfill(self):
        with patch('finance_ai.filing_research.time.sleep'):
            self.collector().collect()
            with self.db.connect() as connection:
                connection.execute('DELETE FROM corporate_filing_exhibits')
                connection.execute("UPDATE corporate_filing_documents SET filed_on='2020-01-01'")
            self.calls=[]
            self.collector().collect()
        self.assertTrue(all(url.endswith('.json') for url in self.calls))


if __name__ == '__main__': unittest.main()
