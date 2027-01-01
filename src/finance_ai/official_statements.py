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


def reports(database, classifier=classify):
    seen = set()
    results = []
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        columns = {r[1] for r in db.execute('PRAGMA table_info(event_versions)')}
        publication = 'v.published_at' if 'published_at' in columns else 'NULL'
        for title, url, stamp, published in db.execute(f"""SELECT v.title,e.canonical_url,v.retrieved_at,{publication}
            FROM event_versions v JOIN events e ON e.id=v.event_id
            WHERE e.provider IN ('Market-Moving Statements','Breaking World News')
            AND v.authority='secondary_news' ORDER BY v.retrieved_at,v.id"""):
            match = classifier(title)
            if not match or url in seen:
                continue
            link = urlsplit(url)
            if link.scheme!='https' or not link.hostname:
                continue
            seen.add(url)
            results.append(dict(**match,headline=title,observed=stamp,published=published,url=url))
    return results[::-1]


def statement_policy():
    return digest(['official-support-v1', NAMES, PATTERN.pattern, DOUBT.pattern, 360, 15])


# Only explicit stock headlines with an uppercase ticker. No inferred size or ownership.
PERSON = r"(?:(?:Rep[.]|Sen[.]|Senator|Representative) (?:[A-Z][A-Za-z'.-]* ){0,3}[A-Z][A-Za-z'.-]*|(?:President )?(?:Donald )?Trump)"
EXCHANGE = r"[(](?:NASDAQ|NYSE):(?P<symbol>[A-Z]{1,5})[)]"
PURCHASES = [
    re.compile(rf"(?P<speaker>{PERSON}) (?:Buys .+? Stock|Adds To .+? Position(?: Again)?), Buying Up To [$][0-9,]+ Of (?P<symbol>[A-Z]{{1,5}})"),
    re.compile(rf"(?P<speaker>{PERSON}) (?i:Buys|Purchases) (?i:Shares of|Shares in) .+? {EXCHANGE}"),
    re.compile(rf".+? {EXCHANGE} Stock Purchase Revealed by (?P<speaker>{PERSON})"),
]
EXCLUDE = re.compile(r"\b(?:option[s]?|calls?|puts?|bond[s]?|rumors?|denies|denied|fake|false|satire|hoax|correction|retracted|spouse|wife|husband|family|trustee|sold|selling|sell[s]?|not|might|could|would|may|if)\b|[?]",re.I)
TICKER_MARKER = re.compile(r'\b(?:NASDAQ|NYSE|AMEX|OTC)\s*:|[$][A-Z]',re.I)
PURCHASE_POLICY = digest(['reported-purchases-v2',TICKER_MARKER.pattern,[p.pattern for p in PURCHASES],EXCLUDE.pattern,360,15,7])


def purchase(title):
    title = ' '.join(title.split())
    if EXCLUDE.search(title):
        return None
    headline = title.rsplit(' - ',1)[0]
    for pattern in PURCHASES:
        match = pattern.fullmatch(headline)
        if match and match['symbol'] != 'SPY':
            ceiling_format = pattern is PURCHASES[0]
            # Count the whole title, including any text after the publisher separator.
            if len(TICKER_MARKER.findall(title)) != (0 if ceiling_format else 1):
                return None
            if ceiling_format and reported_ceiling(title) is None:
                return None
            return dict(**match.groupdict(),subject='Stock purchase')


# Keep the registered V2 matcher unchanged. These extra reports are review-only.
SUFFIX = re.compile(r", (?:Jr\.|Sr\.|III|II|IV)(?= |$)")


def suffix_purchase(title):
    title = ' '.join(title.split())
    suffixes = list(SUFFIX.finditer(title))
    if len(suffixes) != 1 or purchase(title):
        return None
    suffix = suffixes[0]
    shorter = title[:suffix.start()] + title[suffix.end():]
    result = purchase(shorter)
    if not result or not result['speaker'].startswith(('Rep. ', 'Sen. ', 'Representative ', 'Senator ')):
        return None
    # The removed text must immediately follow the reported official, never the company.
    if not title[:suffix.start()].endswith(result['speaker']):
        return None
    result['speaker'] += suffix.group()
    return result


def capture_purchases(db,database,clock):
    return _capture(db,database,clock,PURCHASE_POLICY,purchase)


def capture(db, database, clock):
    return _capture(db,database,clock,statement_policy(),classify)


def _capture(db,database,clock,policy,classifier):
    # Skip all material used to develop each rule.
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
        match = classifier(title)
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
        cohort = 'support '+match['subject'].lower()
        if policy == PURCHASE_POLICY:
            if published <= parse_timestamp(cursor[1]):
                continue
            if db.execute("""SELECT 1 FROM headline_calls WHERE policy=? AND symbol=?
                           AND julianday(observed)>julianday(?)-7""",
                          (policy,match['symbol'],stamp)).fetchone():
                continue
            cohort = 'Reported official stock purchase'
        article = ('purchase-' if policy==PURCHASE_POLICY else 'statement-')+digest(url)
        version = digest([title,url,stamp,publication,provider])
        symbol = match['symbol']
        db.execute('''INSERT OR IGNORE INTO stories
            (article,version,observed,created,source,symbols,title,url,timely,updated)
            VALUES (?,?,?,?,?,?,?,?,?,NULL)''',
            (article,version,stamp,publication,provider,symbol,title,url,int(observed-published<=timedelta(minutes=15))))
        count += db.execute('''INSERT OR IGNORE INTO headline_calls
            (policy,article,version,symbol,observed,recorded,cohort) VALUES (?,?,?,?,?,?,?)''',
            (policy,article,version,symbol,stamp,now.isoformat(),cohort)).rowcount
    db.execute('UPDATE statement_cursor SET last_id=? WHERE policy=?',(last,policy))
    return count

def coverage_groups(rows):
    """Conservative sensitivity check. Group by first receipt, never by outcome."""
    groups = {}
    result = []
    for row in sorted(rows,key=lambda r:(parse_timestamp(r['observed']),r['url'])):
        speaker = row['speaker'].casefold()
        if speaker.endswith('trump') and not speaker.startswith(('sen','rep')):
            speaker = 'trump'
        speaker = re.sub(r'^senator |^sen\. ','sen ',speaker)
        speaker = re.sub(r'^representative |^rep\. ','rep ',speaker)
        key = speaker,row['symbol'],row['subject']
        stamp = parse_timestamp(row['observed'])
        if key not in groups or stamp-groups[key]['start'] >= timedelta(days=7):
            groups[key] = dict(start=stamp,first=row,reports=0)
            result.append(groups[key])
        groups[key]['reports'] += 1
    return result[::-1]


def _study_calls(database, policy):
    from .tagged_news import archive_path
    path = archive_path(database)
    calls = {}
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='headline_calls'").fetchone():
                calls = {article:(title,symbol,session,excess) for article,title,symbol,session,excess in db.execute(
                    """SELECT h.article,s.title,h.symbol,h.session,h.excess FROM headline_calls h
                       JOIN stories s USING(article,version) WHERE h.policy=?""",(policy,))}
    return calls


def coverage_audit(database, rows):
    groups = coverage_groups(rows)
    calls = _study_calls(database,statement_policy())
    output = []
    for group in groups:
        row = group['first']
        match = calls.get('statement-'+digest(row['url']))
        state,score = 'Outside study',None
        if match and match[:2]==(row['headline'],row['symbol']):
            session = match[2]
            if session=='duplicate':
                state = 'Session duplicate'
            elif session:
                score = match[3]
                state = 'Scored' if score is not None else 'Awaiting price'
            else:
                state = 'Awaiting session'
        output.append(dict(**row,reports=group['reports'],state=state,score=score))
    return output


def reported_ceiling(title):
    """Read only the explicit upper bound associated with the matched ticker."""
    headline = ' '.join(title.split()).rsplit(' - ',1)[0]
    if not PURCHASES[0].fullmatch(headline):
        return None
    amount = re.search(r', Buying Up To \$([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*) Of [A-Z]{1,5}$',headline)
    if amount:
        digits = amount[1].replace(',','')
        if len(digits)<=15:
            return int(digits)


def receipt_timing(row, completed):
    """Describe prior search coverage without assuming when a vendor indexed the story."""
    observed = parse_timestamp(row.get('observed'))
    published = parse_timestamp(row.get('published'))
    if not observed or not published or published>observed:
        return dict(delay_minutes=None,coverage='Unknown',late=None)
    delay = (observed-published).total_seconds()
    prior = next((t for t in completed if t<observed),None)
    if prior is None:
        coverage = 'No prior success recorded'
    elif prior>=published:
        coverage = 'Searched since publication'
    else:
        coverage = 'Published since last search'
    return dict(delay_minutes=round(delay/60,1),coverage=coverage,late=delay>21600)


def successful_purchase_searches(database):
    return successful_searches(database, "purchase")


def successful_searches(database, kind):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        if 'search_kind' not in {r[1] for r in db.execute('PRAGMA table_info(ingestion_runs)')}:
            return []
        return [stamp for t, in db.execute("""SELECT completed_at FROM ingestion_runs
            WHERE provider='Market-Moving Statements' AND search_kind=?
            AND status='ok' AND completed_at IS NOT NULL ORDER BY completed_at DESC""", (kind,)) if (stamp:=parse_timestamp(t))]


def purchase_audit(database, rows):
    calls = _study_calls(database,PURCHASE_POLICY)
    groups = {label:[] for label in ('At least $100,000','Below $100,000','Unavailable')}
    details = []
    for row in rows:
        ceiling = reported_ceiling(row['headline'])
        label = ('Unavailable' if ceiling is None else
                 'At least $100,000' if ceiling>=100000 else 'Below $100,000')
        call = calls.get('purchase-'+digest(row['url']))
        state, score = 'Outside study', None
        if call and call[:2]==(row['headline'],row['symbol']):
            session = call[2]
            if session=='duplicate':
                state = 'Session duplicate'
            else:
                score = call[3] if session else None
                state = 'Scored' if score is not None else 'Pending'
                groups[label].append(score)
        details.append(dict(**row,ceiling=ceiling,state=state,score=score))
    summary = []
    for label, values in groups.items():
        scored = [x for x in values if x is not None]
        summary.append(dict(group=label,registered=len(values),scored=len(scored),
                            mean=sum(scored)/len(scored) if scored else None))
    return details,summary


def search_history(database):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        if 'search_kind' not in {r[1] for r in db.execute('PRAGMA table_info(ingestion_runs)')}:
            return []
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute('''SELECT search_kind,completed_at,status,records_seen,
            (SELECT max(prev.completed_at) FROM ingestion_runs prev
             WHERE prev.provider=r.provider AND prev.search_kind=r.search_kind AND prev.status='ok') last_ok
            FROM ingestion_runs r WHERE id IN (
                SELECT max(id) FROM ingestion_runs WHERE provider='Market-Moving Statements'
                AND search_kind IS NOT NULL GROUP BY search_kind)
            ORDER BY search_kind''')]


def purchase_timing(rows, completed, sleep, events):
    """Group by exact receipt timestamp. Local gaps never change eligibility."""
    from .power_evidence import sleep_minutes

    intervals = None if sleep is None or events is None else sleep + events["standby"] + events["jumps"]
    batches = {}
    details = []
    for row in rows:
        timing = receipt_timing(row, completed)
        published = parse_timestamp(row.get("published"))
        observed = parse_timestamp(row.get("observed"))
        overlap = sleep_minutes(intervals, published, observed)
        details.append(dict(row, **timing, local_overlap=overlap))
        if timing["late"] is None:
            continue
        batch = batches.setdefault(observed, dict(reports=0, late=0, searched=0, cutoff_overlap=0))
        batch["reports"] += 1
        batch["late"] += int(timing["late"])
        batch["searched"] += int(any(published <= t < observed for t in completed))
        deadline = published + timedelta(hours=6)
        if timing["late"] and intervals is not None and any(a <= deadline < b for a, b in intervals):
            batch["cutoff_overlap"] += 1
    summary = [{"Received UTC": t.isoformat(), "Reports": b["reports"], "Late": b["late"],
                "Searched before receipt": b["searched"],
                "Late with cutoff in local gap": b["cutoff_overlap"] if intervals is not None else None}
               for t, b in sorted(batches.items(), reverse=True)]
    return details, summary


def repeated_coverage(rows):
    """Inspect receipt clusters without attributing a shared trade or changing eligibility."""
    active, groups = {}, []
    for row in sorted(rows, key=lambda r: (parse_timestamp(r["observed"]), r["url"])):
        symbol, at = row["symbol"], parse_timestamp(row["observed"])
        if symbol not in active or at - active[symbol]["start"] >= timedelta(days=7):
            active[symbol] = dict(start=at, symbol=symbol, buyers=set(), receipts=set(), count=0)
            groups.append(active[symbol])
        group = active[symbol]
        group["buyers"].add(row["speaker"])
        group["receipts"].add(at)
        group["count"] += 1
    return [{"Ticker":g["symbol"], "First receipt UTC":g["start"].isoformat(),
             "Headlines":g["count"], "Receipt times":len(g["receipts"]),
             "Names as reported":" / ".join(sorted(g["buyers"]))}
            for g in reversed(groups) if g["count"] > 1]
