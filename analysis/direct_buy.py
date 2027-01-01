"""Separate shadow study of direct buy recommendations in attributed headlines."""
import re
from urllib.parse import urlsplit
from finance_ai.official_statements import COMPANY, TICKERS
from finance_ai.timeutils import parse_timestamp

START = parse_timestamp("2026-12-29T10:40Z")
BUY = re.compile(
    r"(?P<speaker>(?:President )?(?:Donald (?:J[.] )?)?Trump|"
    r"(?:Senator|Sen[.]|Rep[.]|Representative) [a-z'-]+ [a-z'-]+) "
    r"(?:recommends buying|urges investors to buy|tells investors to buy|"
    r"says investors should buy|encourages investors to buy) "
    rf"(?:(?P<name>{COMPANY}) (?:stock|shares)|shares (?:of|in) (?P<issuer>{COMPANY}))[.!]?",
    re.I)
DOUBT = re.compile(r"[?]|\b(?:denial|denies|denied|fake|hoax|satire|false|parody|rumou?rs?|"
                   r"retracted|correction|debunked|unverified|not|never|fact[ -]?check)\b",re.I)


def classify(title):
    text = " ".join(title.split())
    if text.count(" - ")>1 or DOUBT.search(text):
        return None
    match = BUY.fullmatch(text.split(" - ",1)[0])
    if match:
        name = match["name"] or match["issuer"]
        return dict(speaker=match["speaker"],symbol=TICKERS[name.casefold()],subject="Direct buy")


def attributed(title,url):
    try:
        link = urlsplit(url)
        if (link.scheme=="https" and link.hostname and link.username is None
                and link.password is None and link.port in (None,443)):
            return classify(title)
    except ValueError:
        return None
