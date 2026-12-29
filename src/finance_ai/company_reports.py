"""Secondary reports without explicit tickers. Read-only review, never trade."""
from datetime import timedelta
import re

from .official_statements import EXCLUDE, PERSON, TICKER_MARKER, purchase, reports
from .timeutils import parse_timestamp

NAME = r"[A-Z][A-Za-z0-9.'&-]*(?: [A-Za-z0-9.'&-]+){0,10}"
UNTICKERED = re.compile(
    rf"(?P<speaker>{PERSON}) (?:Buys (?P<stock>{NAME}) Stock|"
    rf"Adds To (?P<position>{NAME}) Position(?: Again)?), "
    r"Buying Up To [$](?P<amount>[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*)"
    r"(?: - Benzinga)?"
)


def company_report(title):
    title = " ".join(title.split())
    if len(title) > 300 or EXCLUDE.search(title) or TICKER_MARKER.search(title):
        return None
    match = UNTICKERED.fullmatch(title)
    if not match:
        return None
    name = match["stock"] or match["position"]
    digits = match["amount"].replace(",", "")
    if len(digits) > 15 or re.search(r"\b(?:and|or|buys|stock|shares|position)\b", name, re.I):
        return None
    return dict(speaker=match["speaker"], company=name, ceiling=int(digits))


def related(row, explicit):
    """Show candidate sources only. Do not infer a transaction or assign a ticker."""
    pattern = re.compile(re.escape(row["company"]) +
                         r"(?: PBC| Inc[.]?| Corp[.]?)? [(](?:NYSE|NASDAQ):[A-Z]{1,5}[)] Stock Purchase Revealed by " +
                         re.escape(row["speaker"]))
    observed = parse_timestamp(row["observed"])
    return [r for r in explicit if r["speaker"] == row["speaker"]
            and pattern.fullmatch(" ".join(r["headline"].split()).rsplit(" - ", 1)[0])
            and abs(parse_timestamp(r["observed"])-observed) <= timedelta(days=7)]


def review(database):
    explicit = reports(database, purchase)
    return [(row, related(row, explicit)) for row in reports(database, company_report)]


def issuer_key(name):
    text = " ".join(name.casefold().split())
    text = re.sub(r"^the ", "", text)
    text = re.sub(r"(?: class [a-z])? common stock$", "", text)
    return re.sub(r",? (?:incorporated|inc|corporation|corp|pbc)[.]?$", "", text)


def directory_index(path):
    import json
    index = {}
    for item in json.loads(path.read_bytes()).values():
        index.setdefault(issuer_key(item["title"]), set()).add(item["ticker"])
    return index


def evidence(row, related_rows, index, lookup=None):
    from .official_statements import receipt_timing
    key = issuer_key(row["company"])
    directory = index.get(key, set()) if index is not None else set()
    mentioned = {r["symbol"] for r in related_rows}
    candidates = directory | mentioned
    if not candidates:
        status = "No candidate"
    elif len(candidates) != 1:
        status = "Multiple candidates"
    else:
        symbol, = candidates
        if not re.fullmatch("[A-Z]{1,5}", symbol):
            status = "Unsupported symbol"
        elif lookup is None:
            status = "Unchecked"
        else:
            try:
                asset = lookup(symbol)
                match = (asset["symbol"] == symbol and asset["status"] == "active"
                         and issuer_key(asset["name"]) == key)
                status = "Active name match" if match else "Check identity or status"
            except (OSError, ValueError, KeyError, AttributeError, TypeError, RuntimeError):
                status = "Lookup unavailable"
    return {"SEC directory": ", ".join(sorted(directory)) or ("No match" if index is not None else "Unavailable"),
            "Related ticker": ", ".join(sorted(mentioned)) or "None",
            "Alpaca asset": status, "Delay (min)": receipt_timing(row, [])["delay_minutes"]}
