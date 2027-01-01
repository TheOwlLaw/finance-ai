"""Collect secondary reports for manual review only. No study or broker writes."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree

from .strategy_experiment import digest

QUERY = '"Trump" ("bought shares" OR "buys shares" OR "purchased shares" OR "stock trades") when:30d'
SUBJECT = re.compile(r"^(?:President )?(?:Donald )?Trump (?:bought|buys|purchased|purchases) ", re.I)
TEAM = re.compile(r"^(?:President )?(?:Donald )?Trump[’']s investment team ", re.I)
NAMES = ('Nvidia', 'Palantir', 'SpaceX', 'Oracle', 'Home Depot', 'Apple', 'Microsoft',
         'Amazon', 'Tesla', 'Meta', 'Alphabet', 'Broadcom', 'AMD', 'Intel')


def review(title):
    headline = ' '.join(title.split()).rsplit(' - ', 1)[0]
    if '?' in headline:
        return None
    if SUBJECT.match(headline):
        label = 'Named buyer in headline'
    elif TEAM.match(headline) and re.search(r'\b(bought|buys|purchased|purchases)\b', headline, re.I):
        label = 'Investment team'
    elif re.search(r'\bTrump\b', headline, re.I) and re.search(r'\bstock trades\b', headline, re.I):
        label = 'Trading coverage'
    else:
        return None
    mentions = [n for n in NAMES if re.search(r'\b' + re.escape(n) + r'\b', headline, re.I)]
    return dict(category=label, mentions=mentions)


def fetch(query=QUERY, classifier=review):
    params = urlencode(dict(q=query, hl='en-US', gl='US', ceid='US:en'))
    with urlopen('https://news.google.com/rss/search?' + params, timeout=15) as response:
        channel = ElementTree.fromstring(response.read()).find('channel')
        if channel is None:
            raise ValueError('Missing RSS channel')
        items = channel.findall('item')
    observed = datetime.now(timezone.utc).isoformat()
    rows = {}
    for item in items:
        title, url = item.findtext('title'), item.findtext('link')
        if title and url and (result := classifier(title)):
            rows[url] = dict(result, title=title, published=item.findtext('pubDate'), url=url)
    return dict(query=query, observed=observed, scanned=len(items), review=list(rows.values()))


def main():
    report = fetch()
    path = Path('research_runs/official-review') / (digest(report) + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as stream:
        json.dump(report, stream, indent=2)
    print(report['scanned'], 'scanned,', len(report['review']), 'for review', path)
    for row in report['review']:
        print(row['category'], row['mentions'], row['published'])


if __name__ == '__main__':
    main()
