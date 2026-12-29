from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser
from dataclasses import replace
import hashlib
import html
import json
import re
import urllib.parse
from zoneinfo import ZoneInfo

from ..mapping import trade_context
from ..models import ScheduledRelease, SourceRecord
from ..timeutils import parse_timestamp, utc_now
from .feeds import fetch_bytes, parse_html_listing, parse_xml_feed, article_publication_time, article_body_text


EASTERN = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")


def event_category(title: str, summary: str = "") -> str:
    text = f" {title} {summary}".lower()
    rules = (
        ("cpi", ("consumer price index", " cpi")), ("ppi", ("producer price index", " ppi")),
        ("jobs", ("employment situation", "jobs report", "unemployment")),
        ("jolts", ("job openings and labor turnover", "jolts")),
        ("gdp", ("gross domestic product", " gdp")),
        ("pce", ("personal income and outlays", "personal consumption expenditures", " pce")),
        ("monetary_policy", ("fomc", "federal funds", "monetary policy")),
        ("trade_tariffs", ("tariff", "trade agreement", "export restriction", "import duty")),
        ("sanctions", ("sanction", "ofac")), ("treasury_finance", ("debt management", "treasury financing")),
        ("executive_action", ("executive order", "presidential action", "memorandum")),
        ("securities_filing", ("filing", "8-k", "10-k", "10-q")),
        ("securities_enforcement", ("enforcement", "trading suspension", "securities fraud")),
    )
    for category, keywords in rules:
        context = trade_context(text) if category == "trade_tariffs" else text
        if any(word in context for word in keywords):
            return category
    return "other_official"


class OfficialAdapter:
    source_type = "official"
    authority = "primary_official"
    polling_seconds = 60
    schedule_url: str | None = None

    def __init__(self, user_agent: str) -> None:
        self.user_agent = user_agent

    @property
    def metadata(self) -> dict:
        return {"source_type": self.source_type, "authority": self.authority,
                "source_url": self.source_url, "schedule_url": self.schedule_url}

    def cursor(self, records) -> str | None:
        return max((record.external_id for record in records), default=None)

    def trusted_record(self, record) -> bool:
        source_host = urllib.parse.urlparse(self.source_url).hostname
        record_host = urllib.parse.urlparse(record.canonical_url).hostname
        return bool(record_host and source_host and
                    (record_host == source_host or record_host.endswith(f".{source_host}")))


class XmlOfficialAdapter(OfficialAdapter):
    def fetch(self):
        payload = fetch_bytes(self.source_url, self.user_agent,
                              accept="application/atom+xml, application/rss+xml, application/xml")
        return [record for record in parse_xml_feed(
            payload, self.name, utc_now(), event_category, self.metadata
        ) if self.trusted_record(record)]


class HtmlOfficialAdapter(OfficialAdapter):
    path_fragments: tuple[str, ...]

    def fetch(self):
        payload = fetch_bytes(self.source_url, self.user_agent, accept="text/html")
        return [record for record in parse_html_listing(
            payload, self.name, self.base_url, self.path_fragments, utc_now(), event_category, self.metadata
        ) if self.trusted_record(record)]


class FederalReserveAdapter(XmlOfficialAdapter):
    name = "Federal Reserve"
    source_url = "https://www.federalreserve.gov/feeds/press_all.xml"
    schedule_url = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
    polling_seconds = 30

    def fetch_schedule(self):
        payload = fetch_bytes(self.schedule_url, self.user_agent, accept="text/html")
        html = payload.decode("utf-8", errors="replace")
        return self.meetings(html, datetime.now(EASTERN).year)

    def meetings(self, html, year):
        # The Fed lists historical years between this year and next year.
        sections = re.split(r'\b(20\d\d)\s+FOMC Meetings\b', html, flags=re.I)
        releases = []
        seen = set()
        for heading, section in zip(sections[1::2], sections[2::2]):
            meeting_year = int(heading)
            if meeting_year not in (year, year+1):
                continue
            cells = re.findall(
                r'fomc-meeting__month[^>]*>(.*?)</div>\s*<div[^>]*fomc-meeting__date[^>]*>(.*?)</div>',
                section, re.S | re.I)
            dates = []
            for month_html, day_html in cells:
                month = re.sub('<[^>]+>', '', month_html).strip().split('/')[-1]
                days = re.sub('<[^>]+>', '', day_html).strip()
                match = re.fullmatch(r'\d{1,2}\s*[-\u2013]\s*(\d{1,2})\*?', days)
                if not match:
                    continue
                local = datetime.strptime(f'{heading} {month} {match[1]} 14:00', '%Y %B %d %H:%M')
                dates.append(local.replace(tzinfo=EASTERN).astimezone(UTC))
            if len(set(dates)) != 8 or len(dates) != 8 or meeting_year in seen:
                raise ValueError('Review changed FOMC regular meeting calendar')
            seen.add(meeting_year)
            for expected in dates:
                releases.append(ScheduledRelease(
                    self.name, f'fomc-{expected.date()}', 'FOMC policy decision', 'monetary_policy',
                    expected, self.schedule_url, {'scheduled_time_basis':'2:00 p.m. ET assumption',
                    'calendar_version':'fomc-regular-v2','calendar_year':meeting_year}))
        if year not in seen:
            raise ValueError('Current FOMC calendar missing')
        return releases


class SecAdapter(XmlOfficialAdapter):
    name = "SEC"
    source_url = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&output=atom"
    polling_seconds = 30


class BlsAdapter(XmlOfficialAdapter):
    name = "BLS"
    source_url = "https://www.bls.gov/feed/bls_latest.rss"
    schedule_url = "https://www.bls.gov/schedule/news_release/bls.ics"
    polling_seconds = 30

    def fetch_schedule(self):
        payload = fetch_bytes(self.schedule_url, self.user_agent, accept="text/calendar")
        releases = calendar_events(self.name, payload, self.schedule_url)
        now = datetime.now(EASTERN)
        if now.month in (12, 1) and any(r.expected_release_at.month == 12 for r in releases):
            year = now.year + int(now.month == 12)
            january = [r for r in releases if r.expected_release_at.year == year and r.expected_release_at.month == 1]
            if not {'cpi','jobs','ppi'}.issubset({r.category for r in january}):
                url = f'https://www.bls.gov/schedule/{year}/01_sched.htm'
                upcoming = fetch_bytes(url,self.user_agent,accept='text/html',timeout=6,attempts=1)
                known = {r.title.casefold() for r in january}
                releases.extend(r for r in january_bls(upcoming,year,url) if r.title.casefold() not in known)
        return releases


def january_bls(payload,year,url):
    text = payload.decode('utf8',errors='replace')
    if not re.search(rf'January\s+{year}\b', text, re.I):
        raise ValueError('Unexpected BLS calendar year')
    results = []
    for day,cell in re.findall(r'<td id="d01(\d\d)">(.*?)</td>',text,re.I|re.S):
        for block in re.findall(r'<p>(.*?)</p>',cell,re.S|re.I):
            match = re.search(r'<strong>(.*?)</strong>.*?(\d{1,2}:\d\d [AP]M)',block,re.I|re.S)
            if not match:
                continue
            title = ' '.join(html.unescape(re.sub('<[^>]+>',' ',match[1])).split())
            expected = datetime.strptime(f'{year}-01-{day} {match[2]}','%Y-%m-%d %I:%M %p')
            expected = expected.replace(tzinfo=EASTERN).astimezone(UTC)
            key = hashlib.sha256(f'{title}{expected}'.encode()).hexdigest()
            results.append(ScheduledRelease('BLS',f'january-{year}-{key}',title,event_category(title),
                                            expected,url,{'calendar':'January monthly listing'}))
    if not {'cpi','jobs','ppi'}.issubset({r.category for r in results}):
        raise ValueError('Incomplete January BLS calendar')
    return results


def calendar_events(provider, payload, url):
    text = re.sub(r'\r*\n[ \t]', '', payload.decode('utf8',errors='replace'))
    releases = []
    for block in text.split('BEGIN:VEVENT')[1:]:
        fields = dict(line.split(':',1) for line in block.split('END:VEVENT')[0].splitlines() if ':' in line)
        if fields.get('STATUS') == 'CANCELLED':
            continue
        title = fields.get('SUMMARY','').replace(r'\,',',').strip()
        key = next((k for k in fields if k.split(';')[0]=='DTSTART'),None)
        if not title or not key:
            continue
        raw = fields[key]
        if re.fullmatch(r'\d{8}T\d{6}Z',raw):
            expected = datetime.strptime(raw,'%Y%m%dT%H%M%SZ').replace(tzinfo=UTC)
        elif key in ('DTSTART;TZID=US-Eastern','DTSTART;TZID=America/New_York') and re.fullmatch(r'\d{8}T\d{6}',raw):
            expected = datetime.strptime(raw,'%Y%m%dT%H%M%S').replace(tzinfo=EASTERN).astimezone(UTC)
        else:
            continue
        key = hashlib.sha256(f'{title}{expected}'.encode()).hexdigest()
        uid = fields.get('UID') if provider == 'BLS' else None
        releases.append(ScheduledRelease(provider,uid or key,title,event_category(title),expected,url,
                                         {'calendar':'agency ICS','uid':fields.get('UID')}))
    if not releases:
        raise ValueError('No timed agency releases')
    return releases


class BeaAdapter(HtmlOfficialAdapter):
    name = "BEA"
    source_url = "https://www.bea.gov/news"
    schedule_url = "https://www.bea.gov/news/schedule"
    base_url = "https://www.bea.gov"
    path_fragments = ("/news/",)
    polling_seconds = 60

    def fetch(self):
        return [record for record in super().fetch()
                if re.search(r"/news/\d{4}/[^/]+/?$", record.canonical_url)]

    def fetch_schedule(self):
        url = self.schedule_url + '/ics/online-calendar-subscription.ics'
        payload = fetch_bytes(url, self.user_agent, accept='text/calendar')
        year = datetime.now(EASTERN).year
        releases = [r for r in calendar_events(self.name,payload,url) if r.expected_release_at.year >= year]
        if not releases:
            raise ValueError('BEA schedule missing current year')
        return releases


class TreasuryListingTimes(HTMLParser):
    """Bind a timestamp only to a single headline within the same listing div."""

    def __init__(self, base_url):
        super().__init__()
        self.base_url = base_url
        self.blocks = []
        self.times = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'div':
            self.blocks.append(([], []))
        if not self.blocks:
            return
        dates, links = self.blocks[-1]
        if tag == 'time':
            dates.append(parse_timestamp(attributes.get('datetime')))
        if tag == 'a' and attributes.get('href'):
            url = urllib.parse.urljoin(self.base_url, attributes['href'])
            if is_treasury_release(url):
                links.append(url)

    def handle_endtag(self, tag):
        if tag == 'div' and self.blocks:
            dates, links = self.blocks.pop()
            if len(links) == 1 and dates:
                self.times.setdefault(links[0], set()).update(dates)


def is_treasury_release(url):
    return re.fullmatch(r"https://home[.]treasury[.]gov/news/press-releases/(?:jy|sm|sb)[0-9]+/?", url, re.I)


class TreasuryAdapter(HtmlOfficialAdapter):
    name = "U.S. Treasury"
    source_url = "https://home.treasury.gov/news/press-releases"
    base_url = "https://home.treasury.gov"
    path_fragments = ("/news/press-releases/",)
    polling_seconds = 60

    def fetch(self):
        records = [record for record in super().fetch() if is_treasury_release(record.canonical_url)]
        if not records:
            raise ValueError('No Treasury release IDs recognized on listing')
        parser = TreasuryListingTimes(self.base_url)
        parser.feed(records[0].raw_content.decode('utf-8', errors='replace'))
        parser.close()
        result = []
        for record in records:
            dates = parser.times.get(record.canonical_url, set())
            if len(dates) == 1 and None not in dates:
                record = replace(record, published_at=next(iter(dates)),
                                 source_metadata={**record.source_metadata,
                                                  'publication_time_basis': 'treasury_listing_time'})
            result.append(record)
        return result


class WhiteHouseAdapter(HtmlOfficialAdapter):
    name = "White House"
    source_url = "https://www.whitehouse.gov/news/"
    base_url = "https://www.whitehouse.gov"
    path_fragments = ("/briefings-statements/", "/presidential-actions/", "/fact-sheets/", "/remarks/", "/releases/")
    polling_seconds = 30

    def __init__(self, user_agent):
        super().__init__(user_agent)
        self._article_cache = {}

    def fetch(self):
        records = [record for record in super().fetch()
                if re.search(r"/(?:briefings-statements|presidential-actions|fact-sheets|remarks|releases)/\d{4}/\d{2}/[^/]+/?$",
                             record.canonical_url, re.I)]
        from .whitehouse_listing import listing_times

        now = utc_now()
        listed = listing_times(records[0].raw_content, now) if records else {}

        def priority(record):
            url = record.canonical_url
            month = re.search(r'/\d{4}/\d{2}/', url).group()
            # Give undated links a chance ahead of older stories. This fallback
            # only controls retrieval order and never sets publication time.
            age = (now - listed[url]).total_seconds() if url in listed else 900
            return month, -age

        records.sort(key=priority, reverse=True)
        urls = dict.fromkeys(r.canonical_url for r in records if self.trusted_record(r))
        unseen = [url for url in urls if url not in self._article_cache]
        expired = sorted(
            (url for url in urls if url in self._article_cache
             and (now - self._article_cache[url][0]).total_seconds() > 600),
            key=lambda url: self._article_cache[url][0],
        )
        scheduled = set((unseen + expired)[:2])
        result = []
        for record in records:
            if record.canonical_url not in urls:
                continue
            if record.canonical_url in listed:
                record = replace(record, source_metadata={**record.source_metadata,
                    'listing_time_hint': listed[record.canonical_url].isoformat()})
            cached = self._article_cache.get(record.canonical_url)
            if record.canonical_url in scheduled:
                scheduled.remove(record.canonical_url)
                payload = published = None
                try:
                    payload = fetch_bytes(record.canonical_url, self.user_agent, timeout=5, attempts=1)
                    if len(payload) > 512000:
                        raise ValueError('article exceeds timing capture limit')
                    published = article_publication_time(payload)
                except Exception:
                    payload = None
                cached = (utc_now(), payload, published)
                self._article_cache.pop(record.canonical_url, None)
                self._article_cache[record.canonical_url] = cached
                while len(self._article_cache) > 64:
                    self._article_cache.pop(next(iter(self._article_cache)))
            if cached and cached[1] is not None and cached[2] is not None:
                body, truncated = article_body_text(cached[1])
                record = replace(record, published_at=cached[2], raw_content=cached[1],
                    retrieved_at=max(record.retrieved_at, cached[0]),
                    summary=body or record.summary,
                    category=event_category(record.title, body or record.summary),
                    source_metadata={**record.source_metadata, 'publication_time_basis':'article:published_time',
                        'article_text_captured':bool(body), 'article_text_truncated':truncated,
                        'article_observed_at':cached[0].isoformat(),
                        'listing_observed_at':record.retrieved_at.isoformat(),
                        'listing_sha256':hashlib.sha256(record.raw_content).hexdigest()})
            result.append(record)
        return result


class NasaContractsAdapter(OfficialAdapter):
    name = 'NASA contracts'
    source_url = ('https://www.nasa.gov/wp-json/wp/v2/press-release?search=contract'
                  '&per_page=10&_fields=id,date_gmt,modified_gmt,link,title,content')
    polling_seconds = 300

    def fetch(self):
        payload = fetch_bytes(self.source_url, self.user_agent, timeout=5, attempts=1, accept='application/json')
        observed = utc_now()
        records = []
        for row in json.loads(payload):
            url = row['link']
            if not url.startswith('https://www.nasa.gov/news-release/'):
                continue
            title = html.unescape(row['title']['rendered'])
            if not re.match(r'^NASA (?:Awards|Selects|Announces\b.*\bAwards)\b', title, re.I):
                continue
            published = parse_timestamp(row['date_gmt']+'Z')
            modified = parse_timestamp(row['modified_gmt']+'Z')
            if not published or not modified or modified < published or published > observed:
                continue
            body = ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', row['content']['rendered'])).split())
            records.append(SourceRecord(
                self.name, str(row['id']), url, title, body[:6000], published, modified, observed,
                json.dumps(row, sort_keys=True).encode(), category='procurement_notice',
                source_metadata={**self.metadata, 'research_only':True, 'recipient_verified':False,
                                 'article_text_truncated':len(body)>6000, 'publication_time_basis':'date_gmt',
                                 'response_sha256':hashlib.sha256(payload).hexdigest()}))
        return records


def official_sources(user_agent: str):
    return [FederalReserveAdapter(user_agent), SecAdapter(user_agent), BlsAdapter(user_agent),
            BeaAdapter(user_agent), TreasuryAdapter(user_agent), WhiteHouseAdapter(user_agent),
            NasaContractsAdapter(user_agent)]
