"""Bounded exhibit discovery and conservative, evidence-linked statement features."""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlsplit

from .providers.feeds import LinkCollector


LEGACY_CLAIM_VERSION = 'explicit-guidance-statements-v1'
CLAIM_VERSION = 'explicit-guidance-statements-v2'
SUPPORTED_CLAIM_VERSIONS = frozenset((LEGACY_CLAIM_VERSION,CLAIM_VERSION))
LABEL = re.compile(r'\b(?:press\s+release|earnings\s+(?:release|presentation)|financial\s+presentation|'
                   r'cfo\s+commentary|supplemental\s+financial|exhibit\s*99|99\.\d+)\b', re.I)
NEGATIVE_CONTEXT = re.compile(r'\b(?:not|no|never|may|might|could|would|will|expects?|expected|'
                              r'intends?|plans?|planned|potential|risks?|if|whether)\b', re.I)
OTHER_OBJECT = re.compile(r'\b(?:dividends?|repurchases?|buybacks?|rating|price target|stock price|'
                          r'share price|interest rate|above|below|versus|compared|against|exceeded)\b', re.I)
VERBS = {'raises': 'raised', 'raised': 'raised', 'increases': 'raised', 'increased': 'raised',
         'lowers': 'lowered', 'lowered': 'lowered', 'reduces': 'lowered', 'reduced': 'lowered',
         'reaffirms': 'reaffirmed', 'reaffirmed': 'reaffirmed', 'maintains': 'reaffirmed', 'maintained': 'reaffirmed'}
ACTIVE = re.compile(r'\b(?P<verb>' + '|'.join(VERBS) + r')\b(?P<bridge>[^.!?;:\n]{0,80}?)\b(?:guidance|outlook)\b', re.I)
PASSIVE = re.compile(r'\b(?:guidance|outlook)\s+(?:was|is|has been)\s+(?P<verb>raised|increased|lowered|reduced|reaffirmed|maintained)\b', re.I)


def select_exhibit_links(payload: bytes, document_url: str, limit: int) -> dict:
    """Only linked HTML/text inside the original issuer/accession directory is eligible."""
    base = urlsplit(document_url)
    if base.scheme != 'https' or base.hostname != 'www.sec.gov' or not re.fullmatch(
            r'/Archives/edgar/data/\d+/\d{18}/[^/]+', base.path):
        raise ValueError('exhibit discovery requires a canonical SEC filing URL')
    directory = base.path.rsplit('/', 1)[0] + '/'
    parser = LinkCollector(); parser.feed(payload.decode('utf-8', errors='replace'))
    links, rejected = {}, []
    for href, label in parser.links:
        if not LABEL.search(label) and not re.search(r'(?:ex(?:hibit)?[-_]?99[-_.]?\d)', href, re.I):
            continue
        url = urljoin(document_url, href)
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or parsed.hostname != 'www.sec.gov' or parsed.port not in (None, 443)
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or not parsed.path.startswith(directory)
                or '/' in parsed.path[len(directory):] or parsed.path == base.path):
            rejected.append('outside_accession_or_noncanonical_url'); continue
        filename = parsed.path[len(directory):]
        if not re.fullmatch(r'[A-Za-z0-9_.-]+\.(?:htm|html|txt)', filename, re.I) or '..' in filename:
            rejected.append('unsupported_document_type_or_path'); continue
        if url not in links:
            links[url] = {'document_url': url, 'label': label[:300]}
    rows = list(links.values())
    return {'selected': rows[:limit], 'deferred': max(0, len(rows)-limit), 'rejected': rejected}


def guidance_statements(text: str, version: str = CLAIM_VERSION) -> list[dict]:
    """Statements about guidance, not consensus surprises or return forecasts.

    Narrow grammar deliberately misses ambiguous tables, implicit comparisons, and
    future intentions. Offsets refer to the exact stored plaintext, never model output.
    """
    if version not in SUPPORTED_CLAIM_VERSIONS:
        raise ValueError('unsupported guidance statement parser version')
    claims = []
    for pattern in (ACTIVE, PASSIVE):
        for match in pattern.finditer(text):
            sentence_start = max(text.rfind('. ', 0, match.start()), text.rfind('! ', 0, match.start()),
                                 text.rfind('? ', 0, match.start()), text.rfind('\n', 0, match.start()))
            prefix = text[max(sentence_start+1, match.start()-100):match.start()]
            bridge = match.groupdict().get('bridge', '') or ''
            if version != LEGACY_CLAIM_VERSION and ('%' in bridge or re.search(
                    r'^\s+(?:could|would|may|might|is expected)\b',text[match.end():match.end()+40],re.I)):
                continue
            if NEGATIVE_CONTEXT.search(prefix + ' ' + bridge) or OTHER_OBJECT.search(bridge):
                continue
            # Changes described relative to prior results are not necessarily a guidance revision.
            if re.search(r'\b(?:and|but|while|however|prior|previous|year.over.year|over)\b', bridge, re.I):
                continue
            if any(match.start() < row['match_end'] and match.end() > row['match_start'] for row in claims):
                continue
            start, end = max(0, match.start()-100), min(len(text), match.end()+180)
            claims.append({'kind': 'explicit_guidance_statement', 'statement_direction': VERBS[match['verb'].lower()],
                           'match_start': match.start(), 'match_end': match.end(),
                           'evidence_start': start, 'evidence_end': end, 'evidence': text[start:end],
                           'parser_version': version, 'return_direction': None})
    return sorted(claims, key=lambda row: row['match_start'])


def summarize_guidance(exhibits: list[dict]) -> dict:
    """Repeated wording is evidence, not multiple independent filing events."""
    matches = [claim for exhibit in exhibits for claim in exhibit['guidance_statements']]
    directions = sorted({claim['statement_direction'] for claim in matches})
    return {'captured_wording': directions[0] if len(directions) == 1 else ('mixed' if directions else 'not_detected'),
            'statement_matches': len(matches),
            'supporting_exhibits': sum(bool(exhibit['guidance_statements']) for exhibit in exhibits),
            'event_unit': 'filing_accession', 'return_direction': None}

def annual_guidance_ranges(text: str) -> list[dict]:
    """Read explicit standalone annual ranges, preserving exact units and offsets."""
    from decimal import Decimal

    pattern = re.compile(
        r'^[ \t]*[▪•-]?[ \t]*(?P<statement>Full[- ]Year[ ]+(?P<year>20[0-9]{2})[ ]+'
        r'(?P<metric>Revenue|Adjusted(?:\([0-9]+\))?[ ]+Diluted[ ]+EPS)[ ]+'
        r'Guidance(?:\([0-9]+\))?[ ]+Range[ ]+of[ ]+'
        r'\$(?P<low>[0-9]{1,6}(?:\.[0-9]{1,4})?)[ ]+to[ ]+'
        r'\$(?P<high>[0-9]{1,6}(?:\.[0-9]{1,4})?)(?P<scale>[ ]+(?:Billion|Million))?)'
        r'[.]?[ \t\r]*$', re.I | re.M)
    rows = []
    for match in pattern.finditer(text):
        revenue = match['metric'].lower() == 'revenue'
        low, high = Decimal(match['low']), Decimal(match['high'])
        if revenue != bool(match['scale']) or high < low:
            continue
        rows.append(dict(parser='annual-guidance-ranges-v1', year=int(match['year']),
                         metric='Revenue' if revenue else 'Adjusted diluted EPS',
                         unit=match['scale'].strip().lower() + ' dollars' if revenue else 'dollars per share',
                         low=str(low), high=str(high), midpoint=str((low + high) / 2),
                         start=match.start('statement'), end=match.end('statement'),
                         evidence=match['statement']))
    return rows
