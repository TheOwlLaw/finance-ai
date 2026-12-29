import unittest
from finance_ai.form4_intake import parse, screen

DOC = b"""<ownershipDocument><documentType>4</documentType>
<issuer><issuerCik>123</issuerCik><issuerTradingSymbol>ABC</issuerTradingSymbol></issuer>
<reportingOwner><reportingOwnerRelationship><isDirector>1</isDirector></reportingOwnerRelationship></reportingOwner>
<nonDerivativeTable><nonDerivativeTransaction>
<securityTitle><value>Class A Common Stock</value></securityTitle>
<transactionDate><value>2026-12-14</value></transactionDate>
<transactionCoding><transactionCode>P</transactionCode></transactionCoding>
<transactionAmounts><transactionShares><value>1200</value></transactionShares>
<transactionPricePerShare><value>10.25</value></transactionPricePerShare>
<transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
<ownershipNature><directOrIndirectOwnership><value>D</value></directOrIndirectOwnership></ownershipNature>
</nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>"""


class IntakeTests(unittest.TestCase):
    def test_issuer_and_document(self):
        for raw in [DOC+DOC,DOC.replace(b'>123<',b'>999<'),DOC.replace(b'>4<',b'>4/A<'),
                    DOC.replace(b'10.25',b'NaN')]:
            with self.assertRaises(ValueError):
                parse(raw,123)

    def test_filter(self):
        pub = '2026-12-18T01:00:00Z'
        self.assertEqual(screen(parse(DOC,'0000000123'),pub),12300)
        for before,after in [(b'>P<',b'>G<'),(b'>D<',b'>I<'),(b'>A<',b'>D<'),
                             (b'12-14',b'12-13'),(b'12-14',b'12-18'),
                             (b'Common Stock',b'Preferred Stock'),(b'>1<',b'>0<')]:
            self.assertEqual(screen(parse(DOC.replace(before,after),123),pub),0)
        for key in ('sales','plan'):
            self.assertEqual(screen(dict(parse(DOC,123),**{key:True}),pub),0)

    def test_interleaves_oldest_and_retries(self):
        from finance_ai.form4_intake import schedule, defer, parse_timestamp, timedelta
        now = parse_timestamp('2026-12-17T22:00:00Z')
        pending = list('abcdefghij')
        retry = {}
        defer(retry,'a','504',now)
        self.assertEqual(list(schedule(pending,retry,now)),list('bcdjefgih'))
        self.assertEqual(list(schedule(pending,retry,now+timedelta(minutes=10)))[:4],list('abcj'))
        defer(retry,'a','504',now+timedelta(minutes=10))
        self.assertNotIn('a',schedule(pending,retry,now+timedelta(minutes=29)))
        self.assertIn('a',schedule(pending,retry,now+timedelta(minutes=30)))

    def test_rate_limit_survives_next_cycle(self):
        import sqlite3
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch, Mock
        from urllib.error import HTTPError
        from finance_ai import form4_intake as intake
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            db = sqlite3.connect(folder/'db')
            db.executescript("""CREATE TABLE events(id,provider,canonical_url);
                CREATE TABLE event_versions(event_id,title,published_at,retrieved_at,version,authority);""")
            now = intake.utc_now()
            for n in (1,2):
                url = f'https://www.sec.gov/Archives/edgar/data/123/00000001232600000{n}/0000000123-26-00000{n}-index.htm'
                db.execute("INSERT INTO events VALUES (?,'SEC',?)",(n,url))
                db.execute("INSERT INTO event_versions VALUES (?,?,?,?,1,'primary_official')",
                           (n,'4 - Example (0000000123) (Issuer)',now.isoformat(),now.isoformat()))
            db.commit()
            db.close()
            cfg = Mock(database_path=folder/'db',user_agent='test')
            with patch.object(intake,'ROOT',folder/'archive'), patch.object(intake.Settings,'from_env',return_value=cfg), patch.object(intake,'sleep'), patch.object(intake,'urlopen',side_effect=HTTPError(url,429,'slow',{},None)) as request:
                self.assertEqual(intake.collect(),900)
                self.assertEqual(request.call_count,1)
                state = intake.coverage(folder)
                self.assertEqual(state['pending'],2)
                self.assertEqual(len(state['retries']),1)
                intake.collect()
                self.assertNotEqual(request.call_args_list[0].args[0].full_url,request.call_args_list[1].args[0].full_url)

class TransactionDateTests(unittest.TestCase):
    def test_preserves_filing_day(self):
        for suffix in (b'', b'-05:00', b'Z', b'+14:00', b'-13:59'):
            result = parse(DOC.replace(b'2026-12-14', b'2026-12-14' + suffix), 123)
            self.assertEqual(result['purchases'][0]['day'], '2026-12-14')
            self.assertEqual(screen(result, '2026-12-18T01:00:00Z'), 12300)

    def test_rejects_invalid_dates(self):
        for day in (b'', b'2026-02-29Z', b'2026-12-14+14:01', b'2026-12-14-05:60',
                    b'2026-12-14T00:00:00Z', b'2026-12-14ZZ', b'2026-12-14+15:00'):
            with self.assertRaises(ValueError):
                parse(DOC.replace(b'2026-12-14', day), 123)

class HoldingChangeTests(unittest.TestCase):
    def record(self, value, extra=b''):
        balance = (b'<postTransactionAmounts><sharesOwnedFollowingTransaction><value>' + value
                   + b'</value>' + extra + b'</sharesOwnedFollowingTransaction></postTransactionAmounts>')
        return DOC.replace(b'<ownershipNature>', balance + b'<ownershipNature>')

    def test_single_line(self):
        raw = self.record(b'4200')
        change = parse(raw, 123)['holding_change']
        self.assertEqual(change['increase_pct'], '40.00')
        self.assertEqual(change['before'], '3000')
        self.assertTrue(change['director'])
        indirect = parse(raw.replace(b'>D<', b'>I<'), 123)
        self.assertFalse(indirect['holding_change']['direct'])
        self.assertEqual(screen(indirect, '2026-12-16T15:00:00Z'), 0)

    def test_ambiguous_and_initial_positions(self):
        self.assertIsNone(parse(self.record(b'1200'), 123)['holding_change']['increase_pct'])
        for raw in (DOC, self.record(b'10'), self.record(b'NaN'),
                    self.record(b'1500', b'<footnoteId id="F1"/>'),
                    self.record(b'1500').replace(b'</nonDerivativeTable>',
                        b'<nonDerivativeTransaction/></nonDerivativeTable>')):
            self.assertNotIn('holding_change', parse(raw, 123))

class ExhibitTests(unittest.TestCase):
    attachment = (b'</XML></TEXT></DOCUMENT>\n<DOCUMENT>\n<TYPE>EX-24\n'
                  b'<SEQUENCE>2\n<FILENAME>poa.htm\n<TEXT>\n'
                  b'<!DOCTYPE html PUBLIC "-//IETF//DTD HTML//EN">\n'
                  b'<html></html></TEXT></DOCUMENT>')

    def test_exhibit_keeps_full_source_digest(self):
        from hashlib import sha256
        raw = DOC + self.attachment
        self.assertEqual(parse(raw, 123)['document'], sha256(raw).hexdigest())
        self.assertEqual(parse(raw, 123)['purchases'], parse(DOC, 123)['purchases'])

    def test_reject_other_declarations_and_duplicate_ownership(self):
        for raw in (b'<!DOCTYPE ownershipDocument>' + DOC, DOC + self.attachment + DOC,
                    DOC + self.attachment.replace(b'EX-24', b'4'),
                    DOC + self.attachment + b'<!DOCTYPE html>',
                    DOC.replace(b'<issuer>', b'<!DOCTYPE html><issuer>') + self.attachment):
            with self.assertRaises(ValueError):
                parse(raw, 123)

class FootnoteOnlyTests(unittest.TestCase):
    def test_referenced_price_excludes_whole_filing(self):
        tx = DOC.split(b'<nonDerivativeTable>')[1].split(b'</nonDerivativeTable>')[0]
        note = b'<footnotes><footnote id="F1">See agreement</footnote></footnotes>'
        unpriced = tx.replace(b'<value>10.25</value>',b'<footnoteId id="F1"/>')
        raw = DOC.replace(b'</nonDerivativeTable>',unpriced+b'</nonDerivativeTable>'+note)
        result = parse(raw,123)
        self.assertEqual(result['unpriced_purchases'][0]['price_refs'],['F1'])
        self.assertEqual(result['unpriced_purchases'][0]['ownership'],'D')
        indirect = parse(raw.replace(b'<value>D</value>',b'<value>I</value>'),123)
        self.assertEqual(indirect['unpriced_purchases'][0]['ownership'],'I')
        self.assertEqual(screen(indirect,'2026-12-15T18:00Z'),0)
        self.assertEqual(len(result['purchases']),1)
        self.assertEqual(screen(result,'2026-12-15T18:00Z'),0)
        with self.assertRaises(ValueError):
            parse(raw.replace(note,b''),123)
        with self.assertRaises(ValueError):
            parse(raw.replace(b'<footnoteId',b'<value>NaN</value><footnoteId'),123)

class ExclusionReportTests(unittest.TestCase):
    def test_mixed_reasons_count_once(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from finance_ai.form4_intake import ROOT,report,digest
        stamp = '2026-12-15T18:00Z'
        result = dict(parse(DOC,123),insider=False,plan=True)
        item = dict(result=result,published=stamp,seen=stamp,checked=stamp,value='0',
                    url='https://www.sec.gov/Archives/edgar/data/123/000000012326000001/0000000123-26-000001-index.htm')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/ROOT).mkdir(parents=True)
            path = root/ROOT/'000000012326000001.json'
            path.write_text(json.dumps(dict(payload=item,sha=digest(item))))
            self.assertEqual(report(root),([0],1,[]))
            excluded = report(root,include_exclusions=True)[3]
            self.assertEqual([r['First exclusion'] for r in excluded],['No director or officer identified'])
