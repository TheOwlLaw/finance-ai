from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser
import hashlib
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree

from ..models import EventTiming, SourceAuthority, SourceRecord
from ..timeutils import parse_timestamp


ATOM = "{http://www.w3.org/2005/Atom}"


def fetch_bytes(url: str, user_agent: str, timeout: int = 20, attempts: int = 3,
                accept: str = "application/xml, text/html;q=0.9") -> bytes:
    if "contact-required" in user_agent or "your-email" in user_agent:
        raise ValueError("FINANCE_AI_USER_AGENT must contain a real contact address")
    request = urllib.request.Request(url, headers={
        "User-Agent": user_agent, "Accept": accept, "Accept-Encoding": "identity",
    })
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and 400 <= exc.code < 500:
                # Do not repeat invalid requests or immediately retry throttled feeds.
                if exc.code != 408:
                    raise
            if attempt + 1 >= attempts:
                raise
            time.sleep(0.5 * (2 ** attempt))
    raise RuntimeError("unreachable")


def element_text(element) -> str:
    return "" if element is None else "".join(element.itertext()).strip()


def parse_xml_feed(payload: bytes, provider: str, retrieved_at: datetime, category_resolver,
                   metadata: dict, *, require_rss=False) -> list[SourceRecord]:
    root = ElementTree.fromstring(payload)
    if require_rss:
        channels = root.findall("channel")
        if root.tag!="rss" or len(channels)!=1 or root.findall(".//error"):
            raise ValueError("Unexpected news RSS response")
        items = channels[0].findall("item")
        if (len(items)!=len(root.findall(".//item"))
                or any(not element_text(item.find("title")) for item in items)):
            raise ValueError("Invalid news RSS items")
    records: list[SourceRecord] = []
    for entry in root.findall(f".//{ATOM}entry"):
        title = element_text(entry.find(f"{ATOM}title"))
        external_id = element_text(entry.find(f"{ATOM}id"))
        summary = element_text(entry.find(f"{ATOM}summary")) or element_text(entry.find(f"{ATOM}content"))
        link_element = entry.find(f"{ATOM}link")
        link = link_element.attrib.get("href", "") if link_element is not None else ""
        published = parse_timestamp(element_text(entry.find(f"{ATOM}published")))
        updated = parse_timestamp(element_text(entry.find(f"{ATOM}updated")))
        if title:
            identity = external_id or link or hashlib.sha256(title.encode()).hexdigest()
            records.append(SourceRecord(
                provider, identity, link, title, summary, published or updated, updated, retrieved_at, payload,
                SourceAuthority.PRIMARY_OFFICIAL, category_resolver(title, summary), EventTiming.UNSCHEDULED,
                source_metadata=metadata,
            ))
    for item in root.findall(".//item"):
        title = element_text(item.find("title"))
        link = element_text(item.find("link"))
        guid = element_text(item.find("guid"))
        summary = element_text(item.find("description"))
        published = parse_timestamp(element_text(item.find("pubDate")))
        if title:
            identity = guid or link or hashlib.sha256(title.encode()).hexdigest()
            records.append(SourceRecord(
                provider, identity, link, title, summary, published, published, retrieved_at, payload,
                SourceAuthority.PRIMARY_OFFICIAL, category_resolver(title, summary), EventTiming.UNSCHEDULED,
                source_metadata=metadata,
            ))
    return list({record.external_id: record for record in records}.values())


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(" ".join(self._text).split())))
            self._href = None


class PublicationMetadata(HTMLParser):
    """Collect explicit article publication instants, excluding modification times."""
    def __init__(self):
        super().__init__()
        self.values = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'meta' and attributes.get('property', '').lower() == 'article:published_time':
            self.values.append(attributes.get('content', ''))


def article_publication_time(payload: bytes):
    parser = PublicationMetadata()
    parser.feed(payload.decode('utf-8', errors='replace'))
    parsed = [parse_timestamp(value) for value in parser.values]
    if not parsed or any(value is None for value in parsed) or len(set(parsed)) != 1:
        return None
    return parsed[0]


class ArticleBody(HTMLParser):
    """Extract the first entry-content div, excluding executable/style content."""
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.blocked = 0
        self.finished = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if self.finished:
            return
        if tag == 'div':
            if self.depth:
                self.depth += 1
            elif 'entry-content' in dict(attrs).get('class', '').split():
                self.depth = 1
        if self.depth and tag in ('script', 'style'):
            self.blocked += 1

    def handle_endtag(self, tag):
        if self.depth and tag in ('script', 'style') and self.blocked:
            self.blocked -= 1
        if self.depth and tag == 'div':
            self.depth -= 1
            if not self.depth:
                self.finished = True

    def handle_data(self, text):
        if self.depth and not self.blocked:
            self.parts.append(text)


def article_body_text(payload: bytes, limit: int = 12000) -> tuple[str, bool]:
    if limit < 1:
        raise ValueError('Article text limit must be positive')
    parser = ArticleBody()
    parser.feed(payload.decode('utf-8', errors='replace'))
    if not parser.finished:
        return '', False
    text = ' '.join(' '.join(parser.parts).split())
    return text[:limit], len(text) > limit


def parse_html_listing(payload: bytes, provider: str, base_url: str, path_fragments: tuple[str, ...],
                       retrieved_at: datetime, category_resolver, metadata: dict) -> list[SourceRecord]:
    parser = LinkCollector()
    parser.feed(payload.decode("utf-8", errors="replace"))
    records: dict[str, SourceRecord] = {}
    for href, title in parser.links:
        url = urllib.parse.urljoin(base_url, href)
        path = urllib.parse.urlparse(url).path.lower()
        if len(title) < 12 or not any(fragment in path for fragment in path_fragments):
            continue
        records[url] = SourceRecord(
            provider, url, url, title, f"Official {provider} listing: {title}", None, None, retrieved_at, payload,
            SourceAuthority.PRIMARY_OFFICIAL, category_resolver(title, title), EventTiming.UNSCHEDULED,
            source_metadata=metadata,
        )
    return list(records.values())
