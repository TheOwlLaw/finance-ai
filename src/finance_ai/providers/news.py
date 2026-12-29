from __future__ import annotations

import hashlib
import json
import urllib.parse
from urllib.error import HTTPError, URLError
from email.utils import parsedate_to_datetime
from time import monotonic
from math import ceil
from datetime import datetime, timezone
from dataclasses import replace

from ..models import EventTiming, SourceAuthority, SourceRecord
from ..timeutils import parse_timestamp, utc_now
from .feeds import fetch_bytes, parse_xml_feed
from .official import event_category


class NewsCooldown(RuntimeError):
    """A host retry delay is active. A skipped download is not a healthy response."""


def retry_seconds(header):
    if header:
        value = header.strip()
        if value.isascii() and value.isdecimal() and len(value) <= 10:
            return max(1, int(value))
        try:
            deadline = parsedate_to_datetime(value)
            if deadline.tzinfo is not None:
                return max(1, (deadline-utc_now()).total_seconds())
        except (TypeError, ValueError, OverflowError):
            pass
    return 60


def rss_selection(records):
    """Prioritize usable recent headlines, preserving feed rank within each tier."""
    if len(records)<=75:
        return records

    def tier(record):
        if record.published_at is not None:
            age = (record.retrieved_at-record.published_at).total_seconds()
            if 0<=age<=900:
                return 0
            if 900<age<=21600:
                return 1
        return 2

    return sorted(records,key=tier)[:75]


class GdeltNewsAdapter:
    """A bounded GDELT DOC adapter; articles remain attributed to their original domains."""

    source_type = "news_aggregator"
    authority = "secondary_news"
    polling_seconds = 60
    base_url = "https://api.gdeltproject.org/api/v2/doc/doc"

    def __init__(self, name: str, query: str, user_agent: str, cooldowns=None) -> None:
        self.name = name
        self.query = query
        self.user_agent = user_agent
        self.cooldowns = {} if cooldowns is None else cooldowns

    def _download(self, url, **options):
        host = urllib.parse.urlsplit(url).hostname
        remaining = self.cooldowns.get(host, 0) - monotonic()
        if remaining > 0:
            raise NewsCooldown(f'{host} retry delay active ({ceil(remaining)}s remaining)')
        streak = ("rate_limits", host)
        try:
            response = fetch_bytes(url, self.user_agent, **options)
        except HTTPError as exc:
            if exc.code == 429:
                count = min(5, self.cooldowns.get(streak, 0) + 1)
                self.cooldowns[streak] = count
                advised = retry_seconds((exc.headers or {}).get('Retry-After'))
                # Honor longer provider instructions even beyond the local cap.
                delay = advised if count == 1 else max(advised, min(900, 60 * 2**(count-1)))
                self.cooldowns[host] = monotonic() + delay
                exc.msg = f'{host} rate limited, retry after {ceil(delay)}s'
            raise
        self.cooldowns.pop(streak, None)
        return response

    @property
    def source_url(self) -> str:
        return self.base_url + "?" + urllib.parse.urlencode({
            "query": self.query, "mode": "artlist", "format": "json",
            "maxrecords": "75", "timespan": "15min", "sort": "datedesc",
        })

    @property
    def metadata(self) -> dict:
        return {"source_type": self.source_type, "authority": self.authority,
                "source_url": self.base_url, "query": self.query,
                "attribution": "GDELT DOC 2.0 and original publisher"}

    def fetch_schedule(self):
        return []

    def fetch(self) -> list[SourceRecord]:
        try:
            payload = self._download(self.source_url, timeout=8, attempts=1,
                                  accept="application/json")
            retrieved = utc_now()
            data = json.loads(payload.decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get('articles'), list):
                raise ValueError('Missing news article list')
        except Exception as primary_error:
            fallback = self._fetch_rss_fallback(primary_error)
            # Both searches share a primary host. Avoid paying the same network
            # timeout twice while the backup is delivering usable records.
            if (fallback and isinstance(primary_error, (URLError, TimeoutError, ConnectionError))
                    and not isinstance(primary_error, HTTPError)):
                host = urllib.parse.urlsplit(self.source_url).hostname
                self.cooldowns[host] = max(self.cooldowns.get(host, 0), monotonic()+120)
            return fallback
        records = []
        for article in data.get("articles", []):
            title = str(article.get("title") or "").strip()
            url = str(article.get("url") or "").strip()
            if not title or not url.startswith("https://"):
                continue
            seen = str(article.get("seendate") or "")
            published = parse_timestamp(seen)
            if published is None:
                try:
                    published = datetime.strptime(seen, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
                except ValueError:
                    published = None
            domain = str(article.get("domain") or urllib.parse.urlparse(url).hostname or "")
            summary = f"GDELT indexed headline from {domain}. Full text remains at the original URL."
            identity = hashlib.sha256(url.encode("utf-8")).hexdigest()
            records.append(SourceRecord(
                self.name, identity, url, title, summary, published, published, retrieved, payload,
                SourceAuthority.SECONDARY_NEWS, event_category(title, summary), EventTiming.UNSCHEDULED,
                source_metadata={**self.metadata, "original_domain": domain,
                                 "source_country": article.get("sourcecountry"),
                                 "language": article.get("language")},
            ))
        return list({record.external_id: record for record in records}.values())

    def _fetch_rss_fallback(self, primary_error: Exception) -> list[SourceRecord]:
        query = self.query.replace(" sourcelang:english", "")
        # Keep the bounded RSS result set focused on the forward study's intake window.
        if self.query == StatementNewsAdapter.targeted:
            query += " when:6h"
        if self.query == StatementNewsAdapter.purchases:
            query += " when:1d"
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
            "q": query, "hl": "en-US", "gl": "US", "ceid": "US:en",
        })
        payload = self._download(url, timeout=12, attempts=2,
                              accept="application/rss+xml, application/xml")
        records = parse_xml_feed(payload, self.name, utc_now(), event_category, {**self.metadata, "rss_query": query}, require_rss=True)
        return [replace(record, authority=SourceAuthority.SECONDARY_NEWS,
                        source_metadata={**record.source_metadata, "transport": "google_news_rss_fallback",
                                         "primary_error": type(primary_error).__name__})
                for record in rss_selection(records)]

    def cursor(self, records: list[SourceRecord]) -> str | None:
        return max((record.provider_time.isoformat() for record in records if record.provider_time), default=None)


class StatementNewsAdapter(GdeltNewsAdapter):
    """Alternate searches within the existing polling budget."""
    targeted = ('(Trump OR senator OR representative OR "Sen." OR "Rep.") '
                '(praises OR backs OR endorses OR supports OR "urges investors" OR "had to back") '
                'sourcelang:english')

    purchases = ('("Rep." OR "Sen." OR "Senator" OR "Representative" OR "Trump") '
                 '("Buying Up To" OR "Stock Purchase Revealed" OR "Buys Shares" OR "Purchases Shares") sourcelang:english')

    def __init__(self, name, query, user_agent, cooldowns=None):
        super().__init__(name,query,user_agent,cooldowns)
        self.next_targeted = None
        self.next_purchase = None
        self.special_count = 0
        self.search_kind = None

    def restore_schedule(self, database):
        """Convert saved attempt times to process-local deadlines once on startup."""
        with database.connect() as c:
            rows = c.execute("""SELECT search_kind,completed_at FROM ingestion_runs
                WHERE provider=? AND search_kind IS NOT NULL AND completed_at IS NOT NULL
                ORDER BY id DESC LIMIT 12""",(self.name,)).fetchall()
        if not rows:
            return
        wall, timer = utc_now(), monotonic()
        def deadline(kind, interval):
            stamp = next((stamp for label,stamp in rows if label==kind), rows[-1][1])
            elapsed = max(0,(wall-parse_timestamp(stamp)).total_seconds())
            return timer+interval-elapsed
        self.next_targeted = deadline('endorsement',300)
        self.next_purchase = deadline('purchase',600)
        self.special_count = next((i for i,(kind,_) in enumerate(rows) if kind=='general'),len(rows))

    def fetch(self):
        now = monotonic()
        if self.next_targeted is None:
            self.next_targeted = now + 300
        if self.next_purchase is None:
            self.next_purchase = now + 600
        # Give the earliest overdue search priority. Reserve at least one
        # general search in three even if cycles take longer than five minutes.
        if self.special_count>=2 or now<min(self.next_purchase,self.next_targeted):
            self.special_count = 0
            self.search_kind = 'general'
            return super().fetch()
        self.special_count += 1
        if self.next_purchase < self.next_targeted:
            self.next_purchase = now + 600
            self.search_kind = 'purchase'
            query = self.purchases
        else:
            self.next_targeted = now + 300
            self.search_kind = 'endorsement'
            query = self.targeted
        return GdeltNewsAdapter(self.name,query,self.user_agent,self.cooldowns).fetch()


def news_sources(user_agent: str) -> list[GdeltNewsAdapter]:
    cooldowns = {}
    return [
        GdeltNewsAdapter(
            "Breaking World News",
            '(tariff OR sanctions OR invasion OR missile OR ceasefire OR coup OR "emergency policy" OR "export restriction") sourcelang:english',
            user_agent, cooldowns,
        ),
        StatementNewsAdapter(
            "Market-Moving Statements",
            '(CEO OR president OR minister OR governor OR chair OR billionaire) (announces OR says OR warns OR resigns OR cuts OR raises) sourcelang:english',
            user_agent, cooldowns,
        ),
    ]
