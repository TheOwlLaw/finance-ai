"""Read-only review of attributed headline language, never trading instructions."""
from contextlib import closing
from datetime import timedelta

from .strategy_experiment import digest
from .timeutils import parse_timestamp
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


def statement_policy():
    return digest(['official-support-v1', NAMES, PATTERN.pattern, DOUBT.pattern, 360, 15])


def capture(db, database, clock):
    # The initial cursor intentionally skips all material used to develop the rule.
    policy = statement_policy()
    db.execute('CREATE TABLE IF NOT EXISTS statement_cursor(policy TEXT PRIMARY KEY, last_id INTEGER, started TEXT)')
    cursor = db.execute('SELECT last_id,started FROM statement_cursor WHERE policy=?',(policy,)).fetchone()
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as source:
        source.execute('BEGIN')
        last = source.execute('SELECT coalesce(max(id),0) FROM event_versions').fetchone()[0]
        if cursor is None:
            db.execute('INSERT INTO statement_cursor VALUES (?,?,?)',(policy,last,clock().isoformat()))
            return 0
        if last < cursor[0]:
            raise ValueError('Statement archive moved backwards')
        rows = source.execute('''SELECT v.id,v.title,e.canonical_url,v.retrieved_at,v.published_at,e.provider
            FROM event_versions v JOIN events e ON v.event_id=e.id
            WHERE v.id>? AND v.version=1 AND v.authority='secondary_news'
            AND e.provider IN ('Market-Moving Statements','Breaking World News')
            AND NOT EXISTS (SELECT 1 FROM events prev JOIN event_versions prior ON prev.id=prior.event_id
                            WHERE prev.canonical_url=e.canonical_url AND prior.id<v.id)
            ORDER BY v.id''',(cursor[0],)).fetchall()
    count = 0
    for _,title,url,stamp,publication,provider in rows:
        match = classify(title)
        if not match:
            continue
        observed, published = parse_timestamp(stamp), parse_timestamp(publication)
        now = clock()
        if not (observed and published and parse_timestamp(cursor[1]) < observed <= now
                and published <= observed and now-published <= timedelta(hours=6)):
            continue
        link = urlsplit(url)
        if link.scheme!='https' or not link.hostname:
            continue
        article = 'statement-'+digest(url)
        version = digest([title,url,stamp,publication,provider])
        symbol = match['symbol']
        db.execute('''INSERT OR IGNORE INTO stories
            (article,version,observed,created,source,symbols,title,url,timely,updated)
            VALUES (?,?,?,?,?,?,?,?,?,NULL)''',
            (article,version,stamp,publication,provider,symbol,title,url,int(observed-published<=timedelta(minutes=15))))
        count += db.execute('''INSERT OR IGNORE INTO headline_calls
            (policy,article,version,symbol,observed,recorded,cohort) VALUES (?,?,?,?,?,?,?)''',
            (policy,article,version,symbol,stamp,now.isoformat(),'support '+match['subject'].lower())).rowcount
    db.execute('UPDATE statement_cursor SET last_id=? WHERE policy=?',(last,policy))
    return count
