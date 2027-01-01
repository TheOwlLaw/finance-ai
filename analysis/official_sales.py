"""Secondary sale headlines, for prospective comparison only."""
import re
from pathlib import Path
from datetime import timedelta
from urllib.parse import urlsplit
from analysis.disclosed_purchases import GdeltNewsAdapter, publish, load, utc_now, parse_timestamp
from finance_ai.official_statements import EXCHANGE, PERSON, EXCLUDE, TICKER_MARKER

ROOT = Path("research_runs/official-sales-v1")
SOURCE = ROOT/"snapshot.json"
QUERIES = ['site:marketbeat.com "Rep." "'+word+'" when:7d'
           for word in ("Stock Sale","Sells","Unloaded by")]
PATTERNS = [
    re.compile(rf"(?P<issuer>.+?) {EXCHANGE} (?:Stock|Shares) Unloaded by (?P<speaker>{PERSON})"),
    re.compile(rf"(?P<speaker>{PERSON}) Sells (?:Off )?Shares of (?P<issuer>.+?) {EXCHANGE}"),
]


def match(title):
    text = " ".join(title.split())
    if not text.endswith(" - MarketBeat") or len(TICKER_MARKER.findall(text))!=1:
        return None
    for pattern in PATTERNS:
        m = pattern.fullmatch(text.removesuffix(" - MarketBeat"))
        if m and m["symbol"]!="SPY" and not EXCLUDE.search(m["issuer"]+" "+m["speaker"]):
            if re.search(r"\b(?:buys?|purchase|unloaded|by|Rep|Sen)\b",m["issuer"],re.I):
                return None
            return m.groupdict()


def capture():
    if not SOURCE.exists():
        hits = {}
        start = utc_now()
        for q in QUERIES:
            rows = GdeltNewsAdapter("Research",q,"FinanceAI/1.0")._fetch_rss_fallback(RuntimeError())
            for r in rows:
                if (match(r.title) and r.published_at and start-timedelta(days=7)<=r.published_at<=start
                        and urlsplit(r.canonical_url).scheme=="https"):
                    hits.setdefault(r.title,dict(title=r.title,url=r.canonical_url,
                        seen=r.retrieved_at.isoformat(),published=r.published_at.isoformat()))
        publish(SOURCE,dict(queries=QUERIES,start=start.isoformat(),hits=list(hits.values())))
    return load(SOURCE)


if __name__=="__main__":
    from analysis.late_purchase_quotes import digest
    data = capture()
    print(digest(data),len(data["hits"]))
    for r in data["hits"]:
        m = match(r["title"])
        print(m["speaker"],m["symbol"],r["published"][:10])
