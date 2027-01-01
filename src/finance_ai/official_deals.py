"""Local review of possible duplicate official deal announcements. No trading."""
from contextlib import closing
from datetime import timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from .timeutils import parse_timestamp

ISSUERS = {'Boeing':'BA', 'Caterpillar':'CAT', 'Microsoft':'MSFT', 'NVIDIA':'NVDA',
           'Apple':'AAPL', 'Amazon':'AMZN', 'Pfizer':'PFE', 'General Motors':'GM',
           'Ford Motor Company':'F', 'Tesla':'TSLA', 'Intel Corporation':'INTC'}
NAME = '(?:' + '|'.join(map(re.escape, ISSUERS)) + ')'
VALUE = r'[$](\d+(?:[.]\d+)?) (million|billion)'
DIRECT = re.compile(rf'\b({NAME}) (?:finalized|secured|won|signed) (?:a |an )?{VALUE} (?:sale|contract|order)\b')
SUMMARY = re.compile(rf'{VALUE} ({NAME}) order\b')
UNCERTAIN = re.compile(r"\b(?:planned|proposed|possible|potential|may|might|could|would|if|expected|denied|not|no|cancel\w*|rumor\w*|consider\w*|seeking|pending)\b|[?]", re.I)


def mentions(text):
    for sentence in re.split(r'(?<=[.!?])\s+', ' '.join(text.split())):
        if UNCERTAIN.search(sentence):
            continue
        for pattern in (DIRECT, SUMMARY):
            for match in pattern.finditer(sentence):
                a, b, c = match.groups()
                name, value, unit = (a,b,c) if pattern is DIRECT else (c,a,b)
                amount = Decimal(value) * (10**9 if unit=='billion' else 10**6)
                if amount > 0 and amount == int(amount):
                    yield ISSUERS[name], int(amount), match.group()


REGULATED = {**ISSUERS, "Google":"GOOGL", "Alphabet":"GOOGL", "Meta Platforms":"META"}
SETTLEMENT = re.compile(
    rf"\b(?:[Ff]orced|[Oo]rdered) ({'|'.join(map(re.escape,REGULATED))}) to pay "
    rf"(?:a record )?{VALUE} (?:in (?:a |an )?)?(FTC|SEC|DOJ) settlement\b")


def settlements(text):
    for sentence in re.split(r'(?<=[.!?])\s+', ' '.join(text.split())):
        if UNCERTAIN.search(sentence) or re.search(r"\b(?:never|disputed|false|appealed|overturned|reversed|allegedly)\b",sentence,re.I):
            continue
        for match in SETTLEMENT.finditer(sentence):
            name,value,unit,agency = match.groups()
            amount = Decimal(value) * (10**9 if unit=='billion' else 10**6)
            if amount > 0 and amount == int(amount):
                yield REGULATED[name],int(amount),match.group(),agency


def group(rows, extract=mentions):
    buckets = {}
    result = []
    seen = set()
    for row in sorted(rows, key=lambda r: (r['observed'], r['url'])):
        for symbol, amount, evidence, *agency in extract(row['summary']):
            key = (symbol, amount, *agency)
            identity = (key, row['url'])
            if identity in seen:
                continue
            seen.add(identity)
            prior = buckets.get(key)
            if prior and row['observed'] - prior['observed'] <= timedelta(days=30):
                prior['sources'].append(row['url'])
                continue
            item = dict(symbol=symbol, dollars=amount, evidence=evidence,
                        observed=row['observed'], published=row['published'], sources=[row['url']])
            if agency:
                item['agency'] = agency[0]
            buckets[key] = item
            result.append(item)
    return result[::-1]


def read_deals(database, extract=mentions):
    rows = []
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for url,body,stamp,raw in db.execute("""SELECT e.canonical_url,v.summary,v.published_at,v.source_metadata_json
                FROM events e JOIN event_versions v ON v.event_id=e.id
                WHERE e.provider='White House' AND v.published_at IS NOT NULL"""):
            parts = urlsplit(url)
            if parts.scheme!='https' or parts.netloc!='www.whitehouse.gov':
                continue
            meta = json.loads(raw or '{}')
            if not meta.get('article_text_captured'):
                continue
            observed = parse_timestamp(meta.get('article_observed_at'))
            published = parse_timestamp(stamp)
            if published and observed and published <= observed:
                rows.append(dict(url=url, summary=body, observed=observed, published=published))
    return group(rows,extract)
