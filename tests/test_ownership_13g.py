from unittest import TestCase
from analysis.ownership_13g import NS, parse, parse_timestamp


class CoverPages(TestCase):
    at = parse_timestamp("2026-12-29T15:00Z")

    def xml(self, pct="7.3", qty="100.00"):
        page = f"""<coverPageHeaderReportingPersonDetails>
        <reportingPersonBeneficiallyOwnedAggregateNumberOfShares>{qty}</reportingPersonBeneficiallyOwnedAggregateNumberOfShares>
        <classPercent>{pct}</classPercent></coverPageHeaderReportingPersonDetails>"""
        return f"""<edgarSubmission xmlns="{NS[1:-1]}"><submissionType>SCHEDULE 13G</submissionType>
        <issuerCik>0000000001</issuerCik>
        <eventDateRequiresFilingThisStatement>12/28/2026</eventDateRequiresFilingThisStatement>
        {page*3}<classPercent>Other text</classPercent></edgarSubmission>""".encode()

    def test_no_double_count(self):
        result = parse(self.xml(),"0000000001",self.at)
        self.assertEqual(result["Largest reported stake (%)"],7.3)
        self.assertTrue(result["Repeated figures"])
        self.assertEqual(result["Reporting persons"],3)
        self.assertEqual(result["Days to filing"],1)

    def test_reject_mismatched_or_invalid_filings(self):
        for raw in [self.xml("101"), self.xml(qty="NaN"), self.xml().replace(b"13G",b"13G/A"),
                    self.xml().replace(b"12/28",b"12/31"), b"<!DOCTYPE a>"+self.xml()]:
            with self.assertRaises(ValueError):
                parse(raw,"0000000001",self.at)
        with self.assertRaises(ValueError):
            parse(self.xml(),"0000000002",self.at)
