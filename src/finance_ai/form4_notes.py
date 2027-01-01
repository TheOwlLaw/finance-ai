"""Read transaction-linked Form 4 notes without modifying screened decisions."""
from pathlib import Path
import re
from time import sleep
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from .afternoon_breadth import load, store
from .form4_intake import LINK, ROOT, LIMIT, Settings, parse, report, utc_now


def extract(raw, cik, document):
    result = parse(raw, cik)
    if result['document'] != document:
        raise ValueError('Changed SEC document')
    xml = ET.fromstring(re.search(rb'<ownershipDocument\b.*?</ownershipDocument>', raw, re.S)[0])
    notes = {}
    for note in xml.findall('footnotes/footnote'):
        key = note.attrib['id']
        if key in notes:
            raise ValueError('Duplicate footnote')
        notes[key] = ' '.join(''.join(note.itertext()).split())
    refs = set()
    for tx in xml.findall('nonDerivativeTable/nonDerivativeTransaction'):
        if (tx.findtext('transactionCoding/transactionCode') == 'P' and
                tx.findtext('transactionAmounts/transactionAcquiredDisposedCode/value') == 'A' and
                tx.findtext('ownershipNature/directOrIndirectOwnership/value') == 'D'):
            refs.update(node.attrib['id'] for node in tx.iter('footnoteId'))
    if refs - notes.keys():
        raise ValueError('Unresolved purchase footnote')
    return dict(document=document, linked=[notes[k] for k in sorted(refs)],
                other=[notes[k] for k in sorted(notes.keys()-refs)],
                remarks=xml.findtext('remarks','').strip(), checked=utc_now().isoformat())


def review(root, row, fetch=False):
    link = LINK.fullmatch(row['SEC'])
    if not link:
        raise ValueError('Invalid SEC filing')
    item = load(root/ROOT/(link[2]+'.json'))
    if item['url'] != row['SEC'] or item['result']['symbol'] != row['Symbol']:
        raise ValueError('Mismatched filing')
    document = item['result']['document']
    path = root/ROOT/'notes'/(link[2]+'.json')
    if 'notes' in item:
        if item['notes']['document'] != document:
            raise ValueError('Mismatched embedded notes')
        return item['notes']
    if not path.exists():
        if not fetch:
            return None
        request = Request(row['SEC'].split('-index.')[0]+'.txt',
                          headers={'User-Agent': Settings.from_env().user_agent})
        sleep(1)
        with urlopen(request, timeout=12) as response:
            data = extract(response.read(LIMIT+1), link[1], document)
        path.parent.mkdir(exist_ok=True)
        store(path, data)
    data = load(path)
    if data['document'] != document:
        raise ValueError('Mismatched notes')
    return data


def context(data):
    if data is None:
        return 'Pending review'
    text = ' '.join(data['linked']).lower()
    if re.search(r'\b(employee (?:stock|share) purchase plan|espp|payroll deductions?)\b', text):
        return 'Employee plan mentioned'
    if re.search(r'\b(private placement|subscription agreement|registered direct offering)\b', text):
        return 'Financing mentioned'
    if re.search(r'\bopen[- ]market\b', text):
        return 'Open market mentioned'
    return 'Other note' if text else 'No linked note'


if __name__ == '__main__':
    for row in report(Path('.'))[2]:
        data = review(Path('.'), row, True)
        print(row['Symbol'], str(data['linked'])[:200], str(data['other'])[:80], data['remarks'][:80], flush=True)
