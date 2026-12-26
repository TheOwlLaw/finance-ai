import unittest

from finance_ai.ownership_review import identity, parse, NS


def fixture(source):
    return f"""<edgarSubmission xmlns="{NS[1:-1]}">
    <submissionType>SCHEDULE 13D</submissionType><issuerCIK>0000000001</issuerCIK>
    <liveTestFlag>LIVE</liveTestFlag><dateOfEvent>12/10/2026</dateOfEvent>
    <fundsSource>{source}</fundsSource></edgarSubmission>""".encode()


class OwnershipReviewTests(unittest.TestCase):
    def test_inheritance_and_uncertain(self):
        raw = fixture('Shares acquired by inheritance for which no consideration was paid.')
        result = parse(raw, '0000000001')
        self.assertIn('exclude',result['reason'])
        self.assertEqual(result['event'],'2026-12-10')
        for source in ['No purchase', 'Purchased shares', 'By inheritance and a cash purchase']:
            self.assertEqual(parse(fixture(source),'0000000001')['reason'],'Manual review')

    def test_wrong_filing(self):
        raw = fixture('Cash')
        for data in [raw.replace(b'LIVE',b'TEST'),raw.replace(b'13D',b'13G'),
                     raw.replace(b'0000000001',b'0000000002'),b'<!DOCTYPE bad>'+raw,
                     fixture('a</fundsSource><fundsSource>b')]:
            with self.assertRaises(ValueError):
                parse(data,'0000000001')

    def test_accession(self):
        title = 'SCHEDULE 13D - EXAMPLE (0000000001) (Subject)'
        url = 'https://www.sec.gov/Archives/edgar/data/1/000000000126123456/0000000001-26-123456-index.htm'
        self.assertTrue(identity(title,url)[2].endswith('/primary_doc.xml'))
        for bad in [url.replace('/1/','/2/'),url.replace('123456-index','123457-index'),
                    url.replace('www.sec.gov','example.org')]:
            with self.assertRaises(ValueError):
                identity(title,bad)
