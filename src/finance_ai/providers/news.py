from __future__ import annotations

import hashlib
import json
import urllib.parse
from datetime import datetime, timezone
from dataclasses import replace

from ..models import EventTiming, SourceAuthority, SourceRecord
from ..timeutils import parse_timestamp, utc_now
from .feeds import fetch_bytes, parse_xml_feed
from .official import event_category


class GdeltNewsAdapter:
    """A bounded GDELT DOC adapter; articles remain attributed to their original domains."""

    source_type = "news_aggregator"
    authority = "secondary_news"
    polling_seconds = 60
    base_url = "https://api.gdeltproject.org/api/v2/doc/doc"

    def __init__(self, name: str, query: str, user_agent: str) -> None:
        self.name = name
        self.query = query
        self.user_agent = user_agent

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
        retrieved = utc_now()
        try:
            payload = fetch_bytes(self.source_url, self.user_agent, timeout=8, attempts=1,
                                  accept="application/json")
            data = json.loads(payload.decode("utf-8"))
        except Exception as primary_error:
            return self._fetch_rss_fallback(retrieved, primary_error)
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

    def _fetch_rss_fallback(self, retrieved, primary_error: Exception) -> list[SourceRecord]:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
            "q": self.query.replace(" sourcelang:english", ""), "hl": "en-US", "gl": "US", "ceid": "US:en",
        })
        payload = fetch_bytes(url, self.user_agent, timeout=12, attempts=2,
                              accept="application/rss+xml, application/xml")
        records = parse_xml_feed(payload, self.name, retrieved, event_category, self.metadata)
        return [replace(record, authority=SourceAuthority.SECONDARY_NEWS,
                        source_metadata={**record.source_metadata, "transport": "google_news_rss_fallback",
                                         "primary_error": type(primary_error).__name__})
                for record in records[:75]]

    def cursor(self, records: list[SourceRecord]) -> str | None:
        return max((record.provider_time.isoformat() for record in records if record.provider_time), default=None)


def news_sources(user_agent: str) -> list[GdeltNewsAdapter]:
    return [
        GdeltNewsAdapter(
            "Breaking World News",
            '(tariff OR sanctions OR invasion OR missile OR ceasefire OR coup OR "emergency policy" OR "export restriction") sourcelang:english',
            user_agent,
        ),
        GdeltNewsAdapter(
            "Market-Moving Statements",
            '(CEO OR president OR minister OR governor OR chair OR billionaire) (announces OR says OR warns OR resigns OR cuts OR raises) sourcelang:english',
            user_agent,
        ),
    ]
