"""Explore whether the stated monthly import price change predicts DBC versus SPY."""
from datetime import date
import hashlib
from html import unescape
import json
from pathlib import Path
import re
import time

from .import_prices import dates, load_panel, moves, fetch_bytes, Settings, digest, URL

UP = ('rose','increased','advanced','climbed','grew','gained','ticked up','edged up')
DOWN = ('fell','declined','decreased','dropped','edged down','ticked down')
PATTERN = re.compile(
    r'(?:U\.S\. import prices|Prices for U\.S\. imports|The price index for U\.S\. imports) '
    r'(?P<verb>[a-z ]{2,18}) (?P<size>\d+\.\d+) percent (?:for the second consecutive month )?in (?P<month>[a-z]+)\b',re.I)


def reading(raw, day):
    text = ' '.join(unescape(re.sub('<[^>]+>', ' ', raw.decode(errors='replace'))).split())
    start = text.lower().find('embargoed')
    if start < 0:
        return None
    lead = text[start:start+650]
    expected = date.fromisoformat(day)
    stamp = expected.strftime('%B ') + str(expected.day) + expected.strftime(', %Y')
    if not re.search(r'8:30 a\.m\. \(E[DS]?T\)',lead[:115]) or stamp not in lead[:115]:
        return None
    heading = re.search(r'IMPORT AND EXPORT PRICE INDEXES\s*[-\u2013]\s*(\w+) (\d{4}) ',lead,re.I)
    if not heading:
        return None
    match = PATTERN.match(lead,heading.end())
    if not match or match['month'].lower()!=heading[1].lower():
        return None
    verb = match['verb'].lower()
    if verb not in UP+DOWN:
        return None
    return float(match['size'])*(1 if verb in UP else -1)


def archive():
    directory = Path('research_runs/import-releases')
    directory.mkdir(exist_ok=True)
    settings = Settings.from_env()
    index = directory.parent/'ximpim.html'
    if not index.exists():
        index.write_bytes(fetch_bytes(URL,settings.user_agent))
    for day in dates(index.read_bytes()):
        if day<'2016-01-01':
            continue
        path = directory/(day+'.html')
        if not path.exists():
            stamp = date.fromisoformat(day).strftime('%m%d%Y')
            time.sleep(1)
            raw = fetch_bytes(f'https://www.bls.gov/news.release/archives/ximpim_{stamp}.htm',
                              settings.user_agent,attempts=1)
            if b'USDL-' not in raw and b'embargoed' not in raw.lower():
                raise ValueError(f'unrecognized BLS release {day}')
            path.write_bytes(raw)
        yield day,path.read_bytes()


def main():
    from statistics import fmean, median
    directory,_,_,_,days,prices,raw = load_panel()
    previous = dict(zip(days[1:],days))
    rows, skipped = [], []
    for day,content in archive():
        if not days[0]<=day<=days[-1]:
            continue
        change = reading(content,day)
        if not change or day not in previous:
            skipped.append(day)
            continue
        rows.append(dict(day=day,change=change,sha=hashlib.sha256(content).hexdigest(),
                         **moves(day,previous[day],prices)))
    report = dict(rule='import-direction-v1',panel=digest(raw),rows=rows,skipped=skipped)
    dest = directory/f'import-direction-{digest(report)[:16]}.json'
    dest.write_text(json.dumps(report,indent=2,allow_nan=False))
    print(dest,len(rows),len(skipped))
    for start,end in [('2016','2023'),('2023','2027')]:
        means = []
        for up in (True,False):
            group = [r for r in rows if start<=r['day']<end and (r['change']>0)==up]
            if group:
                values = [r['net'] for r in group]
                means.append(fmean(values))
                print(start,up,len(values),sum(v>0 for v in values),
                      round(100*fmean(values),3),round(100*median(values),3))
        if len(means)==2:
            print('rise minus decline pp', round(100*(means[0]-means[1]),3))


if __name__ == '__main__':
    main()
