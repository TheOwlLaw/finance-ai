"""Prospective study of explicit recipient wording in official NASA releases."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import re
import sqlite3

from .strategy_experiment import digest
from .timeutils import parse_timestamp

ISSUERS = {'Northrop Grumman Systems Corporation':'NOC','Rocket Lab':'RKLB',
           'Lockheed Martin Corporation':'LMT','The Boeing Company':'BA','Viasat':'VSAT'}
DIRECT = re.compile(r'\bNASA(?:, on behalf of [^,]{1,120},)? (?:has )?(?:awarded (?:a |the )?contract to|selected) ('
                    +'|'.join(map(re.escape,ISSUERS))+r')(?= (?:for|to) |[.]?$)')
VENDORS = re.compile(r'\bThe first vendors to work with NASA[’\x27]s [^.]{1,160} mission are (Rocket Lab) and Impulse Space, the agency announced')
EXCLUDE = re.compile(r'\b(?:cancel\w*|terminat\w*|retract\w*|rescinded|denied|if|not|never)\b|[?]',re.I)
POLICY = digest(['nasa-recipient-v1',ISSUERS,DIRECT.pattern,VENDORS.pattern,EXCLUDE.pattern,360,15])


def recipient(body):
    names = []
    for sentence in re.split(r'(?<=[.!?])\s+',body):
        if not EXCLUDE.search(sentence):
            names.extend(DIRECT.findall(sentence)+VENDORS.findall(sentence))
    return ISSUERS[names[0]] if len(names)==1 else None


def capture(db,database,clock):
    db.execute('CREATE TABLE IF NOT EXISTS statement_cursor(policy TEXT PRIMARY KEY, last_id INTEGER, started TEXT)')
    cursor = db.execute('SELECT last_id,started FROM statement_cursor WHERE policy=?',(POLICY,)).fetchone()
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as source:
        source.row_factory = sqlite3.Row
        source.execute('BEGIN')
        last = source.execute('SELECT coalesce(max(id),0) FROM event_versions').fetchone()[0]
        if cursor is None:
            db.execute('INSERT INTO statement_cursor VALUES (?,?,?)',(POLICY,last,clock().isoformat()))
            return 0
        if last<cursor[0]:
            raise ValueError('NASA archive moved backwards')
        rows = source.execute("""SELECT v.*,e.canonical_url FROM event_versions v JOIN events e ON v.event_id=e.id
            WHERE v.id>? AND e.provider='NASA contracts' AND v.version=1 AND v.authority='primary_official'
            ORDER BY v.id""",(cursor[0],)).fetchall()
    count = 0
    for row in rows:
        url = row['canonical_url']
        if not re.fullmatch(r'https://www[.]nasa[.]gov/news-release/[a-z0-9-]+/?',url):
            continue
        symbol = recipient(row['summary'])
        published,modified,observed = (parse_timestamp(row[k]) for k in ('published_at','provider_time','retrieved_at'))
        now = clock()
        if not (symbol and published and modified and observed and
                parse_timestamp(cursor[1])<published<=modified<=observed<=now<=published+timedelta(hours=6)):
            continue
        article = 'nasa-'+digest(url.rstrip('/'))
        version = digest([row['title'],row['summary'],row['provider_time'],row['retrieved_at']])
        if db.execute('SELECT 1 FROM headline_calls WHERE policy=? AND article=?',(POLICY,article)).fetchone():
            continue
        db.execute("""INSERT INTO stories(article,version,observed,created,source,symbols,title,url,timely,updated)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",(article,version,observed.isoformat(),published.isoformat(),
            'NASA contracts',symbol,row['title'],url,int(now-published<=timedelta(minutes=15)),modified.isoformat()))
        db.execute("""INSERT INTO headline_calls(policy,article,version,symbol,observed,recorded,cohort)
            VALUES (?,?,?,?,?,?,'NASA named recipient')""",(POLICY,article,version,symbol,observed.isoformat(),now.isoformat()))
        count += 1
    db.execute('UPDATE statement_cursor SET last_id=? WHERE policy=?',(last,POLICY))
    return count
