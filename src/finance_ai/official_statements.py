"""Read-only review of attributed headline language, never trading instructions."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from .official_deals import ISSUERS

NAMES = {**ISSUERS, 'Intel':'INTC', 'Lockheed Martin':'LMT', 'AMD':'AMD',
         'Google':'GOOGL', 'Alphabet':'GOOGL', 'Meta Platforms':'META'}
TICKERS = {name.casefold():symbol for name,symbol in NAMES.items()}
COMPANY = '|'.join(re.escape(n) for n in sorted(NAMES,key=len,reverse=True))
PATTERN = re.compile(
    rf"^(?P<speaker>(?:President )?(?:Donald (?:J[.] )?)?Trump|(?:Senator|Sen[.]|Rep[.]|Representative) [a-z'-]+ [a-z'-]+) "
    rf"(?P<verb>praises|backs|endorses|supports|says he supports|says had to back|urges investors to buy) "
    rf"(?P<name>{COMPANY})(?P<role>(?:['’]s)? (?:CEO|chief executive|chairman|founder))?"
    rf"(?P<stock> shares| stock)?(?P<rest>.*)$", re.I)
DOUBT = re.compile(r"[?]|\b(?:denies|denied|rumor|satire|fake|false|not|never|reportedly|if|could|may|might)\b",re.I)


def classify(title):
    title = ' '.join(title.split())
    m = PATTERN.fullmatch(title)
    if not m or DOUBT.search(title):
        return None
    if m['rest'] and not re.match(r'^(?:[.,:!]| (?:-|for |to |after |amid |at |during |in ))',m['rest'],re.I):
        return None
    if m['verb'].lower()=='urges investors to buy' and not m['stock']:
        return None
    if m['role'] and m['stock']:
        return None
    kind = 'Executive' if m['role'] else 'Stock' if m['stock'] else 'Company'
    return dict(speaker=m['speaker'],symbol=TICKERS[m['name'].casefold()],subject=kind)


def reports(database):
    seen = set()
    results = []
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for title, url, stamp in db.execute("""SELECT v.title,e.canonical_url,v.retrieved_at
            FROM event_versions v JOIN events e ON e.id=v.event_id
            WHERE e.provider IN ('Market-Moving Statements','Breaking World News')
            AND v.authority='secondary_news' ORDER BY v.retrieved_at,v.id"""):
            match = classify(title)
            if not match or url in seen:
                continue
            link = urlsplit(url)
            if link.scheme!='https' or not link.hostname:
                continue
            seen.add(url)
            results.append(dict(**match,headline=title,observed=stamp,url=url))
    return results[::-1]
