"""Read-only research on DOE financing releases. No order or signal hooks."""
from contextlib import closing
from html import unescape
from pathlib import Path
import re
import sqlite3

from .providers.feeds import fetch_bytes
from .timeutils import utc_now, parse_timestamp

SITE = 'https://www.energy.gov'
PATH = re.compile(r'href="(/articles/[a-z0-9-]+)"')
MONEY = re.compile(r'\$[\d,.]+ (?:million|billion)\b', re.I)


def extract(html):
    title = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
    published = re.search(r'<time datetime="([^"]+)"', html)
    if not title or not published or not parse_timestamp(published[1]):
        raise ValueError('DOE release missing title or publication time')
    def plain(value):
        return ' '.join(unescape(re.sub('<[^>]*>', ' ', value)).split())
    title = plain(title[1])
    paragraphs = [plain(p) for p in re.findall(r'<p\b[^>]*>(.*?)</p>', html, re.S)]
    for text in paragraphs:
        amounts = MONEY.findall(text)
        if not amounts or not re.search(r'\b(loans?|financing|guarantee)\b',text,re.I):
            continue
        flags = []
        if re.search(r'\bconditional\b',text,re.I):
            flags.append('Conditional')
        if re.search(r'\bup to\b',text,re.I):
            flags.append('Upper limit')
        if len(amounts)>1:
            flags.append('Multiple amounts')
        return (title, published[1], ', '.join(amounts), ', '.join(flags) or 'Review terms', text)
    raise ValueError('No financing paragraph with a dollar amount')


def collect(root, download=fetch_bytes):
    def fetch(path):
        return download(SITE+path,'FinanceAI public research',timeout=8,attempts=1).decode()
    paths = list(dict.fromkeys(p for p in PATH.findall(fetch('/newsroom'))
                              if re.search(r'-(loans?|financing|guarantee)-',p+'-')))
    added = 0
    with closing(sqlite3.connect(Path(root)/'doe_financing.sqlite3')) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS releases(
            url TEXT, observed TEXT, title TEXT, published TEXT, amounts TEXT,
            flags TEXT, evidence TEXT, UNIQUE(url,title,published,evidence))""")
        for path in paths[:5]:
            values = extract(fetch(path))
            with db:
                added += db.execute('INSERT OR IGNORE INTO releases VALUES (?,?,?,?,?,?,?)',
                                    (SITE+path,utc_now().isoformat(),*values)).rowcount
    return added


def recent(root):
    path = Path(root)/'doe_financing.sqlite3'
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute('SELECT * FROM releases ORDER BY observed DESC LIMIT 20')]

# Manually reviewed release versions only. The hash covers the URL, publication
# time, title, terms and evidence. New issuers require independent verification.
REVIEWED = {
    '6ed81e0db6f2e3372a21642de8862f04c8cb8c621ef1f342124e5620dbf552bb':
        ('FRVO', 'DOE conditional loan / FRVO pilot'),  # SEC CIK 1853868
}
POLICY = 'doe-reviewed-next-open-v1'


def capture_financing(db, database, clock):
    from datetime import timedelta
    from .strategy_experiment import digest
    path = Path(database).parent/'doe_financing.sqlite3'
    if not path.is_file():
        return 0
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as source:
        source.row_factory = sqlite3.Row
        rows = source.execute('''SELECT * FROM releases WHERE rowid IN
            (SELECT min(rowid) FROM releases GROUP BY url)''').fetchall()
    count = 0
    for release in rows:
        row = dict(release)
        stamp = row.pop('observed')
        version = digest(row)
        if version not in REVIEWED:
            continue
        observed, published = parse_timestamp(stamp), parse_timestamp(row['published'])
        now = clock()
        if not (published and observed and published <= observed <= now <= published+timedelta(hours=24)):
            continue
        symbol, cohort = REVIEWED[version]
        article = 'doe-'+digest(row['url'])
        db.execute('''INSERT OR IGNORE INTO stories
            (article,version,observed,created,source,symbols,title,url,timely,updated)
            VALUES (?,?,?,?,?,?,?,?,?,NULL)''',
            (article,version,stamp,row['published'],'Department of Energy',symbol,
             row['title'],row['url'],int(observed-published<=timedelta(minutes=15))))
        count += db.execute('''INSERT OR IGNORE INTO headline_calls
            (policy,article,version,symbol,observed,recorded,cohort) VALUES (?,?,?,?,?,?,?)''',
            (POLICY,article,version,symbol,stamp,now.isoformat(),cohort)).rowcount
    return count
