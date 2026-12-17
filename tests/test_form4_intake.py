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
