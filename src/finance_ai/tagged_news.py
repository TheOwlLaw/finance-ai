"""Bounded, ticker-tagged news for local research only."""
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlencode, urlsplit

from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now


def archive_path(database):
    return Path(str(database)+'.news.sqlite3')


def initialize_stories(db):
    db.execute("""CREATE TABLE IF NOT EXISTS stories (
            article TEXT, version TEXT, observed TEXT, created TEXT, source TEXT, symbols TEXT,
            title TEXT, url TEXT, timely INTEGER, updated TEXT, PRIMARY KEY(article,version))""")


def collect(market, symbols, database, plan=None):
    params = dict(symbols=','.join(sorted(symbols)),limit=50,sort='desc',include_content='false')
    key = digest(params)
    with closing(sqlite3.connect(archive_path(database))) as db, db:
        initialize_stories(db)
        db.execute('CREATE TABLE IF NOT EXISTS news_boundary(query_hash TEXT PRIMARY KEY, article TEXT, updated TEXT)')
        boundary = db.execute('SELECT article,updated FROM news_boundary WHERE query_hash=?',(key,)).fetchone()
    tokens = set()
    totals = dict(seen=0,new=0,timely=0,revisions=0,skipped=0)
    head = None
    # Allow recovery across overnight gaps without expanding prediction eligibility.
    for index in range(3):
        try:
            page = market._get('/v1beta1/news?'+urlencode(params))
            observed = utc_now()
            rows = page['news']
            counts = save_page(rows,observed,symbols,database,plan)
        except Exception as exc:
            if not index:
                raise
            return dict(**totals,status='partial',pages=index,coverage='fetch_failed',
                        error=type(exc).__name__,more_available=True)
        for name in totals:
            totals[name] += counts[name]
        ids = [(str(r['id']),r['updated_at']) for r in rows if r.get('id') and r.get('updated_at')]
        if not index and ids:
            head = ids[0]
        token = page.get('next_page_token')
        if not token:
            reason = 'end'
        elif boundary in ids:
            reason = 'overlap'
        elif ids and (parse_timestamp(ids[-1][1]) or observed) < observed-timedelta(hours=72):
            reason = 'age_limit'
        elif token in tokens:
            reason = 'repeated_token'
        elif index == 2:
            reason = 'page_limit'
        else:
            params['page_token'] = token
            tokens.add(token)
            continue
        complete = reason in ('end','overlap','age_limit')
        if complete and head:
            with closing(sqlite3.connect(archive_path(database))) as db, db:
                db.execute('INSERT OR REPLACE INTO news_boundary VALUES (?,?,?)',(key,*head))
        return dict(**totals,status='ok' if complete else 'partial',pages=index+1,coverage=reason,
                    observed=observed.isoformat(),more_available=bool(token))


def acceptable_url(url):
    try:
        parsed = urlsplit(url or "")
        return parsed.scheme == "https" and bool(parsed.hostname)
    except ValueError:
        return False


def save_page(rows,observed,symbols,database,plan):
    new = fresh = skipped = revisions = 0
    with closing(sqlite3.connect(archive_path(database))) as db, db:
        initialize_stories(db)
        if plan:
            from .headline_study import initialize, record
            initialize(db)
        for r in rows:
            created = parse_timestamp(r.get('created_at'))
            tags = sorted(symbols.intersection(r.get('symbols') or []))
            url = r.get('url') or ''
            title = (r.get('headline') or '').strip()
            if not (r.get('id') and title and tags and acceptable_url(url)):
                skipped += 1
                continue
            article = str(r['id'])
            source = r.get('source') or 'unknown'
            version = digest([title,url,tags,source,r.get('created_at'),r.get('updated_at')])
            prior = db.execute('SELECT 1 FROM stories WHERE article=? LIMIT 1',(article,)).fetchone()
            timely = bool(not prior and created and timedelta(0)<=observed-created<=timedelta(minutes=15))
            inserted = db.execute('INSERT OR IGNORE INTO stories VALUES (?,?,?,?,?,?,?,?,?,?)',
                                  (article,version,observed.isoformat(),created.isoformat() if created else None,
                                   source,', '.join(tags),title,url,timely,r.get('updated_at'))).rowcount
            if inserted:
                if plan and not prior and created and created <= observed <= created+timedelta(hours=6):
                    record(db,plan,r,version,observed)
                new += int(not prior)
                fresh += int(timely)
                revisions += int(bool(prior))
    return dict(seen=len(rows),new=new,timely=fresh,revisions=revisions,skipped=skipped)


def latest(database):
    path = archive_path(database)
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute("""SELECT symbols, title, source, created, observed, url, timely
            FROM stories WHERE rowid IN (SELECT MAX(rowid) FROM stories GROUP BY article)
            ORDER BY observed DESC, created DESC LIMIT 25""")]


def watchlist(root):
    config = root/'config'
    issuers = json.loads((config/'filing_research.json').read_text(encoding='utf8'))['issuers']
    shadow = json.loads((config/'cross_market_shadow_v1.json').read_text(encoding='utf8'))
    return {r['symbol'] for r in issuers}.union(shadow['symbols'],shadow['sectors'],shadow['context'])
