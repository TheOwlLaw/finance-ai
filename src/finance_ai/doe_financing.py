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
