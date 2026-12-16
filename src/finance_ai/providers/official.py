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
        ("trade_tariffs", ("tariff", "trade agreement", "export restriction")),
        ("sanctions", ("sanction", "ofac")), ("treasury_finance", ("debt management", "treasury financing")),
        ("executive_action", ("executive order", "presidential action", "memorandum")),
        ("securities_filing", ("filing", "8-k", "10-k", "10-q")),
        ("securities_enforcement", ("enforcement", "trading suspension", "securities fraud")),
    )
    return next((category for category, keywords in rules if any(word in text for word in keywords)), "other_official")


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
        releases = []
        for block in payload.decode("utf-8", errors="replace").replace("\r\n ", "").split("BEGIN:VEVENT"):
            values = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
            summary = values.get("SUMMARY", "")
            raw_start = next((value for key, value in values.items() if key.startswith("DTSTART")), "")
            match = re.search(r"(\d{8})T?(\d{4,6})?", raw_start)
            if not summary or not match:
                continue
            clock = (match.group(2) or "083000")[:6].ljust(6, "0")
            expected = datetime.strptime(match.group(1) + clock, "%Y%m%d%H%M%S").replace(tzinfo=EASTERN).astimezone(UTC)
            uid = values.get("UID") or hashlib.sha256(f"{summary}{expected}".encode()).hexdigest()
            releases.append(ScheduledRelease(
                self.name, uid, summary, event_category(summary), expected, values.get("URL", self.schedule_url),
                {"calendar": "BLS national releases"},
            ))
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
        payload = fetch_bytes(self.schedule_url, self.user_agent, accept="text/html")
        html = re.sub(r"\s+", " ", payload.decode("utf-8", errors="replace"))
        year = datetime.now(EASTERN).year
        releases = []
        pattern = re.compile(
            r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}).{0,200}?(\d{1,2}:\d{2})\s*(AM|PM).{0,500}?>([^<>]{8,200})<",
            re.I,
        )
        for month, day, clock, ampm, title in pattern.findall(html):
            try:
                local = datetime.strptime(f"{year} {month} {day} {clock} {ampm}", "%Y %B %d %I:%M %p").replace(tzinfo=EASTERN)
            except ValueError:
                continue
            title = " ".join(title.split())
            expected = local.astimezone(UTC)
            external_id = hashlib.sha256(f"{title}{expected}".encode()).hexdigest()
            releases.append(ScheduledRelease(
                self.name, external_id, title, event_category(title), expected, self.schedule_url,
                {"schedule": "BEA release schedule"},
            ))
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
        # URL month is scheduling priority only, never a publication timestamp.
        records.sort(key=lambda record: re.search(r'/\d{4}/\d{2}/', record.canonical_url).group(), reverse=True)
        budget = 2
        result = []
        for record in records:
            if not self.trusted_record(record):
                continue
            now = utc_now()
            cached = self._article_cache.get(record.canonical_url)
            if cached and budget and (now - cached[0]).total_seconds() > 600:
                cached = None
            if cached is None and budget:
                budget -= 1
                payload = published = None
                try:
                    payload = fetch_bytes(record.canonical_url, self.user_agent, timeout=5, attempts=1)
                    if len(payload) > 512000:
                        raise ValueError('article exceeds timing capture limit')
                    published = article_publication_time(payload)
                except Exception:
                    payload = None
                cached = (utc_now(), payload, published)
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
