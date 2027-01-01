"""Review-only attributed praise. Keep the registered support classifier frozen."""
import re
from datetime import timedelta

from .official_statements import COMPANY, PATTERN, TICKERS, reports
from .timeutils import parse_timestamp

NAME = re.compile(r" [A-Z][a-zA-Z'-]+(?: [A-Z][a-zA-Z'-]+){1,2}")
EXCLUDE = re.compile(r"[?]|\b(?:denies|denied|rumou?rs?|satire|fake|false|not|never|reportedly|if|"
                     r"hoax|correction|retracted|allegedly|stock|shares|buys|bought|sells)\b", re.I)


def praise(title):
    text = " ".join(title.split())
    headline = text.rsplit(" - ", 1)[0]
    m = PATTERN.fullmatch(headline)
    if (not m or not m["role"] or m["verb"].lower() != "praises" or EXCLUDE.search(text)
            or len(re.findall(rf"\b(?:{COMPANY})\b", headline, re.I)) != 1):
        return None
    rest = m["rest"].split(",", 1)[0]
    if rest and (not NAME.fullmatch(rest) or re.search(r"\b(?:could|might|may|would)\b", rest, re.I)):
        return None
    symbol = TICKERS[m["name"].casefold()]
    if any(t != symbol for t in re.findall(r"\(([A-Z]{1,5})\)", headline)):
        return None
    return dict(speaker=m["speaker"], symbol=symbol, subject="Executive praise")


def review(database):
    for row in reports(database, praise):
        published, observed = (parse_timestamp(row[k]) for k in ("published", "observed"))
        if published and observed and published <= observed:
            yield dict(row, delay_minutes=round((observed-published)/timedelta(minutes=1), 1))
