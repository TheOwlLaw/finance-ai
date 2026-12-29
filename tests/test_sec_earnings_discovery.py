import unittest
from analysis.sec_earnings_discovery import candidates


class EarningsDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.rows=[("8-K - Example (0000000001) (Filer)", "AccNo: 0000000001-26-000001 <br>Item 2.02: Results")]
        self.directory={"0":dict(cik_str=1,ticker="ABC")}

    def test_new_and_already_seen(self):
        self.assertEqual(candidates(self.rows*2,self.directory,set()),[dict(cik="0000000001",symbol="ABC")])
        self.assertFalse(candidates(self.rows,self.directory,{"0000000001"}))
        self.assertFalse(candidates(self.rows,self.directory,set(),{"0000000001-26-000001"}))

    def test_exact_item_and_unique_mapping(self):
        title,summary=self.rows[0]
        self.assertFalse(candidates([(title,summary.replace("2.02","2.01"))],self.directory,set()))
        self.assertFalse(candidates([(title.replace("8-K","8-K/A"),summary)],self.directory,set()))
        self.directory["1"]=dict(cik_str=1,ticker="ABD")
        self.assertFalse(candidates(self.rows,self.directory,set()))

    def test_unrelated_success_does_not_close_missing_exhibit(self):
        from analysis.sec_earnings_discovery import complete_filings, hashlib, Path, sqlite3
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        with TemporaryDirectory() as tmp, sqlite3.connect(":memory:") as db:
            path = Path(tmp)/"filing.htm"
            path.write_bytes(b"sample")
            db.executescript("""
                CREATE TABLE corporate_filing_documents(accession,document_url,raw_path,content_hash,filed_on);
                CREATE TABLE corporate_filing_exhibits(accession,document_url);
                INSERT INTO corporate_filing_exhibits VALUES ('other','url');
            """)
            db.execute("INSERT INTO corporate_filing_documents VALUES ('a','parent',?,?,'2026-12-23')",
                       (str(path),hashlib.sha256(b"sample").hexdigest()))
            with patch("analysis.sec_earnings_discovery.select_exhibit_links",
                       return_value={"selected":[{"document_url":"url"}]}):
                self.assertEqual(complete_filings(db,3,"2026-12-20"),set())
                db.execute("INSERT INTO corporate_filing_exhibits VALUES ('a','url')")
                self.assertEqual(complete_filings(db,3,"2026-12-20"),{"a"})
                path.write_bytes(b"changed")
                self.assertEqual(complete_filings(db,3,"2026-12-20"),set())
