"""Prospective headline study, isolated from the trading ledger."""
from contextlib import closing
from decimal import Decimal
from datetime import datetime, timedelta
import json
import re
import sqlite3

from .nasa_forward import capture as capture_nasa, POLICY as NASA
from .insider_experiment import daily_prices
from .ownership_study import POLICY as OWNERSHIP, capture_ownership
from .doe_financing import POLICY as DOE, capture_financing
from .official_statements import capture, statement_policy, capture_purchases, PURCHASE_POLICY
from pathlib import Path
from .strategy_experiment import NY, digest
from .tagged_news import archive_path, collect, initialize_stories, watchlist
from .timeutils import parse_timestamp, utc_now


POSITIVE = re.compile(
    r'\b(?:raises|boosts|increases|lifts) (?:its )?(?:(?:full.year|annual|quarterly|revenue|earnings|eps|fy[0-9]*) ){0,3}(?:guidance|outlook|forecast)\b'
    r'|\b(?:wins|secures|awarded) (?:a |an )?(?:new )?(?:\$[\d,.]+ ?(?:million|billion|m|b) )?contract\b',re.I)
UNCERTAIN = re.compile(r"\?|\b(?:no|not|never|may|might|could|if|would|expected|expects|rumor|denies|cuts|lowers|withdraws|loses|fails|previously)\b|n't\b",re.I)


def named_action(plan, symbol, title):
    """Require a subject adjacent to the verb, independent of vendor tags."""
    title = ' '.join(title.split())
    if UNCERTAIN.search(title):
        return False
    names = '|'.join(re.escape(n) for n in plan['names'][symbol])
    subject = re.match(rf'^(?:{names})(?: (?:Inc|Corp|Corporation|Co)[.]?)? ', title, re.I)
    if not subject:
        return False
    action = title[subject.end():]
    if action.lower().startswith(('is awarded ', 'was awarded ')):
        action = action.split(' ',1)[1]
    match = POSITIVE.match(action)
    if not match:
        return False
    if action.lower().startswith('awarded ') and not re.match(r'^ by ', action[match.end():], re.I):
        return False
    return True


def rating_policy(plan):
    return digest(['analyst-rating-v1', plan['issuers'], plan['names']])


def rating_change(plan, symbol, title):
    """Match the rated issuer, never the analyst's ticker."""
    title = ' '.join(title.split())
    if UNCERTAIN.search(title):
        return None
    names = '|'.join(re.escape(n) for n in plan['names'][symbol])
    rating = r'(?:strong buy|buy|outperform|overweight|hold|neutral|equal[- ]weight|market perform|underperform|underweight|sell)'
    match = re.fullmatch(
        rf"([\w.&' -]{{2,60}}?) (Upgrades|Downgrades) (?:{names})(?: (?:Inc|Corp|Corporation|Co)[.]?)?"
        rf" to {rating}(?: from {rating})?[.]?", title, re.I)
    if not match or re.search(r'\b(?:plans|reportedly|considering|potential|after|as|sees|analysts expect|upgrades|downgrades)\b',match[1],re.I):
        return None
    return 'upgrade' if match[2].lower() == 'upgrades' else 'downgrade'


def target_policy(plan):
    return digest(['analyst-price-target-v1', plan['issuers'], plan['names'], 15, 360])


def target_change(plan, symbol, title):
    title = ' '.join(title.split())
    names = '|'.join(re.escape(n) for n in plan['names'][symbol])
    price = r'\$((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)'
    match = re.fullmatch(
        rf"([\w.&' -]{{2,60}}?) (raises|reduces|adjusts|hikes|trims|cuts|lowers) "
        rf"(?:price target (?:on|for) (?:{names})|(?:{names}) price target)"
        rf"(?: to {price} from {price})?[.]?", title, re.I)
    if not match or UNCERTAIN.search(match[1]) or re.search(r'\b(?:reportedly|after|potential|as|considers|plans|previous|why|how)\b', match[1], re.I):
        return None
    verb = match[2].lower()
    direction = None if verb == 'adjusts' else ('up' if verb in ('raises','hikes') else 'down')
    if match[3]:
        new, old = (Decimal(v.replace(',', '')) for v in match.group(3, 4))
        numeric = 'up' if new > old else 'down'
        if min(new, old) <= 0 or new == old or direction not in (None, numeric):
            return None
        direction = numeric
    return direction


def guidance_policy(plan):
    return digest(['annual-guidance-v1', plan['issuers'], plan['names'], 15, 360, 7])


def annual_guidance(plan, symbol, title):
    """Require the issuer to revise its own annual financial outlook."""
    names = '|'.join(re.escape(n) for n in plan['names'][symbol])
    quarter = r'(?:Q[1-4]|[1-4]Q|(?:first|second|third|fourth)[ -]quarter)'
    results = rf'reports {quarter} (?:(?:fiscal )?20\d\d )?(?:financial results|results|performance|revenue growth) and '
    match = re.fullmatch(
        rf'(?:{names})(?: (?:Inc|Corp|Corporation|Co)[.]?)? (?:{results})?'
        rf'(raises|boosts|lifts|lowers|cuts|reduces) (?:its )?'
        rf'(?:full[ -]year|annual|fiscal year|fiscal 20\d\d|FY ?20\d\d) (?:20\d\d )?'
        rf'(?:(?:financial|revenue|earnings|EPS) )?(?:guidance|outlook|forecast)'
        rf'(?: amid {quarter} earnings (?:beat|miss))?[.]?',
        ' '.join(title.split()), re.I)
    if match:
        return 'up' if match[1].lower() in ('raises','boosts','lifts') else 'down'
    return None


def record(db, plan, row, version, observed):
    tags = row.get('symbols') or []
    if len(tags)!=1 or tags[0] not in plan['issuers']:
        return
    title = ' '.join(row['headline'].split())
    group = 'positive' if named_action(plan,tags[0],title) else 'comparison'
    rating = rating_change(plan, tags[0], title)
    stamp = utc_now()
    created = parse_timestamp(row['created_at'])
    if not created <= observed <= stamp <= created+timedelta(hours=6):
        return
    timely = stamp <= created+timedelta(minutes=15)
    calls = [(digest(plan), group)] if timely else []
    if timely and rating:
        calls.append((rating_policy(plan), rating))
    target = target_change(plan, tags[0], title)
    if target:
        delay = 'timely' if timely else 'delayed'
        calls.append((target_policy(plan), f'target {target} ({delay})'))
    guidance = annual_guidance(plan, tags[0], title)
    if guidance:
        policy = guidance_policy(plan)
        # Suppress repeated coverage across sessions, but keep a reversal.
        prior = db.execute("""SELECT cohort, recorded FROM headline_calls
            WHERE policy=? AND symbol=? ORDER BY recorded DESC, rowid DESC LIMIT 1""",
            (policy, tags[0])).fetchone()
        label = f'guidance {guidance}'
        if not prior or not prior[0].startswith(label) or stamp-parse_timestamp(prior[1]) >= timedelta(days=7):
            delay = 'timely' if timely else 'delayed'
            calls.append((policy, f'{label} ({delay})'))
    for policy, cohort in calls:
        db.execute('''INSERT OR IGNORE INTO headline_calls
            (policy,article,version,symbol,observed,recorded,cohort) VALUES (?,?,?,?,?,?,?)''',
            (policy,str(row['id']),version,tags[0],observed.isoformat(),stamp.isoformat(),cohort))


SECTORS = {symbol: fund for fund, names in {
    'XLK': 'AAPL MSFT NVDA AMD', 'XLE': 'XOM CVX', 'XLP': 'WMT COST KO PEP',
    'XLF': 'JPM MA V', 'XLI': 'LMT CAT UPS', 'XLV': 'ABBV PFE UNH',
    'XLY': 'AMZN HD', 'XLC': 'DIS',
}.items() for symbol in names.split()}


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS headline_retry (
        policy TEXT, article TEXT, retry_at TEXT NOT NULL, PRIMARY KEY(policy,article))""")
    db.execute("""CREATE TABLE IF NOT EXISTS headline_sector (
        policy TEXT, article TEXT, fund TEXT, gap REAL, evidence TEXT,
        attempts INTEGER DEFAULT 0, PRIMARY KEY(policy,article))""")
    db.execute('''CREATE TABLE IF NOT EXISTS headline_calls (
        policy TEXT, article TEXT, version TEXT, symbol TEXT, observed TEXT, recorded TEXT,
        cohort TEXT, session TEXT, closing TEXT, excess REAL, evidence TEXT, attempts INTEGER DEFAULT 0,
        PRIMARY KEY(policy,article))''')


def assign(db, policy, calendar):
    rows = db.execute('''SELECT * FROM headline_calls WHERE policy=? AND session IS NULL
                         ORDER BY observed,article''',(policy,)).fetchall()
    for row in rows:
        ready = parse_timestamp(row['recorded'])+timedelta(minutes=15)
        for day in calendar:
            if datetime.fromisoformat(day['date']+'T'+day['open']).replace(tzinfo=NY) < ready:
                continue
            duplicate = db.execute('SELECT 1 FROM headline_calls WHERE policy=? AND symbol=? AND session=?',
                                   (policy,row['symbol'],day['date'])).fetchone()
            closing = datetime.fromisoformat(day['date']+'T'+day['close']).replace(tzinfo=NY)
            db.execute('UPDATE headline_calls SET session=?,closing=? WHERE policy=? AND article=?',
                       ('duplicate' if duplicate else day['date'],closing.isoformat(),policy,row['article']))
            break


def measure(row, market, now):
    close = parse_timestamp(row['closing'])
    if close+timedelta(minutes=16)>now:
        return None
    day = row['session']
    end = min(now-timedelta(minutes=16),datetime.fromisoformat(day+'T23:59:59').replace(tzinfo=NY))
    bars = {s:daily_prices(market.daily_bars(s,day,end.isoformat()))[day] for s in (row['symbol'],'SPY')}
    stock, spy = bars[row['symbol']],bars['SPY']
    return stock['c']*.999/(stock['o']*1.001)-spy['c']/spy['o'],json.dumps(dict(bars=bars,checked=now.isoformat()))


def price_sector(db, policies, market, now):
    """Use the original stock prices. Missing sector data never invalidates SPY."""
    placeholders = ','.join('?' for _ in SECTORS)
    row = db.execute(f"""SELECT h.* FROM headline_calls h LEFT JOIN headline_sector s USING(policy,article)
        WHERE h.policy IN (?,?,?,?,?,?,?,?,?) AND h.symbol IN ({placeholders})
        AND h.excess IS NOT NULL AND h.session!='duplicate' AND s.gap IS NULL
        AND coalesce(s.attempts,0)<5 AND julianday(h.closing)<=julianday(?)
        ORDER BY coalesce(s.attempts,0),h.session,h.article LIMIT 1""",
        (*policies,*SECTORS,(now-timedelta(minutes=16)).isoformat())).fetchone()
    if not row:
        return None
    fund, day = SECTORS[row['symbol']], row['session']
    key = row['policy'],row['article'],fund
    try:
        stock = json.loads(row['evidence'])['bars'][row['symbol']]
        end = min(now-timedelta(minutes=16),datetime.fromisoformat(day+'T23:59:59').replace(tzinfo=NY))
        sector = daily_prices(market.daily_bars(fund,day,end.isoformat()))[day]
        gap = stock['c']*.999/(stock['o']*1.001)-sector['c']/sector['o']
        evidence = json.dumps(dict(fund=fund,day=day,bar=sector,checked=now.isoformat()),allow_nan=False)
    except Exception as exc:
        with db:
            db.execute("""INSERT INTO headline_sector(policy,article,fund,attempts) VALUES (?,?,?,1)
                ON CONFLICT(policy,article) DO UPDATE SET attempts=attempts+1 WHERE gap IS NULL""",key)
        return dict(status='missing',error=type(exc).__name__)
    with db:
        db.execute("""INSERT INTO headline_sector(policy,article,fund,gap,evidence) VALUES (?,?,?,?,?)
            ON CONFLICT(policy,article) DO UPDATE SET gap=excluded.gap,evidence=excluded.evidence,
            fund=excluded.fund WHERE gap IS NULL""",(*key,gap,evidence))
    return dict(status='scored',fund=fund)


def active_policies(plan):
    return (digest(plan), rating_policy(plan), target_policy(plan), guidance_policy(plan), statement_policy(), OWNERSHIP, DOE, PURCHASE_POLICY, NASA)


def matched_sectors(db, plan, policy, cohort):
    """Keep original cohorts intact. Compare identical complete sessions across benchmarks."""
    rows = db.execute("""
        SELECT h.session, h.symbol, h.excess, s.fund, s.gap,
            EXISTS(SELECT 1 FROM headline_calls c
                   WHERE c.policy=? AND c.cohort='comparison' AND c.session=h.session
                   AND c.symbol=h.symbol AND c.policy!=h.policy)
        FROM headline_calls h LEFT JOIN headline_sector s USING(policy,article)
        WHERE h.policy=? AND h.cohort=? AND h.session!='duplicate'
        ORDER BY h.session,h.symbol""", (digest(plan), policy, cohort))
    days, gaps, overlaps = {}, [], 0
    for day, symbol, excess, fund, gap, overlap in rows:
        overlaps += overlap
        pairs = days.setdefault(day, [])
        if excess is None or gap is None or not fund or SECTORS.get(symbol) != fund:
            pairs.append(None)
        else:
            gaps.append(gap)
            pairs.append((excess, gap))
    peers = {}
    if cohort != "comparison":
        for day, avg in db.execute("""
            SELECT c.session, avg(c.excess) FROM headline_calls c
            WHERE c.policy=? AND c.cohort='comparison' AND c.session!='duplicate'
            AND c.symbol IS NOT NULL AND NOT EXISTS(
                SELECT 1 FROM headline_calls h WHERE h.policy=? AND h.session=c.session
                AND h.symbol=c.symbol)
            GROUP BY c.session HAVING count(*)=count(c.excess)""", (digest(plan), policy)):
            peers[day] = avg
    spy, sector, peer = [], [], []
    for day, pairs in days.items():
        if None not in pairs:
            spy.append(sum(p[0] for p in pairs)/len(pairs))
            sector.append(sum(p[1] for p in pairs)/len(pairs))
            if day in peers:
                peer.append(spy[-1] - peers[day])
    return dict(sector_n=len(gaps), sector_mean=sum(gaps)/len(gaps) if gaps else None,
                paired_days=len(sector), paired_spy=sum(spy)/len(spy) if spy else None,
                paired_sector=sum(sector)/len(sector) if sector else None,
                sector_without_best=(sum(sector)-max(sector))/(len(sector)-1) if len(sector)>1 else None,
                peer_days=len(peer), peer_gap=sum(peer)/len(peer) if peer else None,
                overlaps=overlaps)


def scorecard(root, database):
    """Read archived outcomes even if the latest worker cycle is unavailable."""
    path = archive_path(database)
    if not path.is_file():
        return []
    plan = json.loads((root/'config/issuer_headline_v2.json').read_text(encoding='utf8'))
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='headline_calls'").fetchone():
            return []
        rows = db.execute("""WITH daily AS (
            SELECT policy, cohort, session, count(*) AS calls, count(excess) AS scored,
                sum(excess IS NULL AND attempts>0) AS retries,
                sum(excess IS NOT NULL AND excess>0) AS wins, sum(excess) AS total,
                avg(excess) AS day_mean
            FROM headline_calls WHERE policy IN (?,?,?,?,?,?,?,?,?) AND session!='duplicate'
            GROUP BY policy, cohort, session)
            SELECT policy, cohort, sum(calls) AS calls, sum(scored) AS scored, sum(retries) AS retries,
                sum(wins) AS wins, count(day_mean) AS scored_days, avg(day_mean) AS daily_excess,
                sum(scored=calls) AS complete_days,
                sum(scored>0 AND scored<calls) AS partial_days,
                avg(CASE WHEN scored=calls THEN day_mean END) AS complete_excess,
                sum(CASE WHEN scored=calls AND day_mean>0 THEN 1 ELSE 0 END) AS winning_days,
                CASE WHEN sum(scored=calls)>1 THEN
                    (sum(CASE WHEN scored=calls THEN day_mean END)
                     -max(CASE WHEN scored=calls THEN day_mean END))
                    /(sum(scored=calls)-1) END AS without_best_day,
                sum(total)/nullif(sum(scored),0) AS mean_excess
            FROM daily GROUP BY policy, cohort ORDER BY cohort""",active_policies(plan))
        results = [dict(r, sector_n=0, sector_mean=None, paired_days=0, paired_spy=None,
                        paired_sector=None, sector_without_best=None, peer_days=0, peer_gap=None, overlaps=0) for r in rows]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='headline_sector'").fetchone():
            for r in results:
                r.update(matched_sectors(db, plan, r.pop("policy"), r["cohort"]))
        else:
            for r in results:
                r.pop("policy")
        return results


def refresh(root, database, broker, news, market):
    plan = json.loads((root/'config/issuer_headline_v2.json').read_text(encoding='utf8'))
    policies = active_policies(plan)
    # Commit each local source before attempting the remote news request.
    local = {}
    errors = {}
    if Path(database).is_file():
        with closing(sqlite3.connect(archive_path(database))) as db:
            initialize_stories(db)
            initialize(db)
            for key, source in [('ownership_calls', capture_ownership), ('statement_calls', capture),
                                ('financing_calls', capture_financing), ('purchase_calls', capture_purchases),
                                ('nasa_calls', capture_nasa)]:
                try:
                    with db:
                        local[key] = source(db, database, utc_now)
                except Exception as exc:
                    errors[key] = type(exc).__name__
    try:
        result = collect(news,watchlist(root),database,plan)
    except Exception as exc:
        result = dict(status='unavailable', error=type(exc).__name__)
    result.update(local)
    if errors:
        result['local_errors'] = errors
        if result['status'] == 'ok':
            result['status'] = 'partial'
    now = utc_now()
    with closing(sqlite3.connect(archive_path(database))) as db:
        db.row_factory = sqlite3.Row
        initialize(db)
        initialize_stories(db)
        pending = db.execute('SELECT min(recorded) FROM headline_calls WHERE policy IN (?,?,?,?,?,?,?,?,?) AND session IS NULL',policies).fetchone()[0]
        if pending:
            start = parse_timestamp(pending).astimezone(NY).date()
            calendar = broker.calendar(start.isoformat(),(now.date()+timedelta(days=12)).isoformat())
            with db:
                for policy in policies:
                    assign(db,policy,calendar)
        result.update(price_next(db, policies, market, now))
        result['sector_pricing'] = price_sector(db, policies, market, now)
        result['study'] = [dict(r) for r in db.execute("""SELECT cohort,count(*) AS calls,count(excess) AS scored,
            avg(excess) AS mean_excess,count(distinct symbol) AS issuers,count(distinct session) AS sessions
            FROM headline_calls WHERE policy IN (?,?,?,?,?,?,?,?,?) AND session!='duplicate' GROUP BY cohort""",policies)]
    return result

def price_next(db, policies, market, now):
    """One request per cycle. Back off persistent failures without dropping calls."""
    slots = ",".join("?" for _ in policies)
    row = db.execute(f"""SELECT h.* FROM headline_calls h
        LEFT JOIN headline_retry r USING(policy,article)
        WHERE h.policy IN ({slots}) AND h.session!='duplicate' AND h.excess IS NULL
        AND julianday(h.closing)<=julianday(?)
        AND (r.retry_at IS NULL OR julianday(r.retry_at)<=julianday(?))
        ORDER BY h.attempts,h.session,h.article LIMIT 1""",
        (*policies,(now-timedelta(minutes=16)).isoformat(),now.isoformat())).fetchone()
    if not row:
        return {}
    key = row["policy"], row["article"]
    try:
        outcome = measure(row, market, now)
    except Exception:
        minutes = min(360, 2**min(row["attempts"],9)) if row["attempts"] else 0
        retry = (now+timedelta(minutes=minutes)).isoformat()
        with db:
            db.execute("UPDATE headline_calls SET attempts=attempts+1 WHERE policy=? AND article=? AND excess IS NULL", key)
            db.execute("INSERT OR REPLACE INTO headline_retry VALUES (?,?,?)", (*key,retry))
        return dict(pricing="retry_pending", retry_at=retry)
    if outcome:
        with db:
            db.execute("UPDATE headline_calls SET excess=?,evidence=? WHERE policy=? AND article=? AND excess IS NULL",
                       (*outcome,*key))
            db.execute("DELETE FROM headline_retry WHERE policy=? AND article=?", key)
    return {}
