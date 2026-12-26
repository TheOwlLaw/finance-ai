"""White House listing timestamps for retrieval priority only."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import re
from urllib.parse import urljoin


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.matches = {}

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag=='li':
            if self.depth:
                self.depth += 1
                self.ambiguous = True
            elif 'wp-block-post' in (attr.get('class') or '').split():
                self.depth = 1
                self.links, self.times, self.ambiguous = set(), [], False
        elif self.depth:
            if len(attr) != len(attrs):
                self.ambiguous = True
            if tag=='a' and attr.get('href'):
                url = urljoin('https://www.whitehouse.gov/',attr['href'])
                if re.fullmatch(r'https://www\.whitehouse\.gov/[^/]+/\d{4}/\d{2}/[^/?#]+/?',url):
                    self.links.add(url)
            elif tag=='time':
                self.times.append(attr.get('datetime') or '')

    def handle_endtag(self,tag):
        if tag!='li' or not self.depth:
            return
        self.depth -= 1
        if not self.depth and not self.ambiguous and len(self.links)==1:
            url, = self.links
            if len(self.times)!=1 or url in self.matches:
                self.matches[url] = None
                return
            try:
                value = datetime.fromisoformat(self.times[0])
                self.matches[url] = value.astimezone(timezone.utc) if value.tzinfo else None
            except (ValueError,OverflowError):
                self.matches[url] = None


def listing_times(raw, now):
    parser = Cards()
    try:
        parser.feed(raw.decode('utf-8', errors='replace'))
        parser.close()
    except (ValueError, AssertionError):
        return {}
    return {url:t for url,t in parser.matches.items() if t is not None and t<=now}
