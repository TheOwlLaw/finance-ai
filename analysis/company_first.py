"""Secondary company-first attribution review. No orders or study registration."""
import re
from finance_ai.official_statements import COMPANY,TICKERS,PERSON,reports
from finance_ai.executive_praise import EXCLUDE
from finance_ai.timeutils import parse_timestamp

FORM = re.compile(
    rf"(?P<name>(?i:{COMPANY}))(?: [(](?:(?:NASDAQ|NYSE):)?(?P<ticker>[A-Z]{{1,5}})[)])? "
    rf"(?i:(?:(?:wins|gets|receives) (?:backing|support|praise|an endorsement) from|"
    rf"(?:(?:is|was) )?(?:backed|endorsed|praised|supported) by)) (?P<speaker>{PERSON})[.!]?"
)
BLOCK = re.compile(r"\b(?:parody|opinion|unconfirmed|debunked|misleading|would|rumoured|rumored)\b",re.I)


def match(title):
    text = " ".join(title.split())
    if BLOCK.search(text) or EXCLUDE.search(text) or text.count(" - ")>1:
        return None
    m = FORM.fullmatch(text.split(" - ",1)[0])
    if not m:
        return None
    symbol = TICKERS[m["name"].casefold()]
    if m["ticker"] and m["ticker"]!=symbol:
        return None
    if symbol in ("INTC","AAPL") and not m["ticker"] and m["name"].lower() in ("intel","apple"):
        return None
    return dict(symbol=symbol,speaker=m["speaker"],subject="Reported company support")


def review(database,now):
    rows = []
    for row in reports(database,match):
        p,t = (parse_timestamp(row[k]) for k in ("published","observed"))
        if p and t and p<=t<=now:
            rows.append(dict(Company=row["symbol"],Speaker=row["speaker"],Headline=row["headline"],
                             Received=row["observed"],Source=row["url"]))
    return rows
