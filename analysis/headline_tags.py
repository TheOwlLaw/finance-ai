"""Audit company-name mentions missed by ticker filters. Research only."""
from collections import Counter
from pathlib import Path
import re
from urllib.parse import urlencode

from finance_ai.config import Settings
from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.tagged_news import watchlist
from finance_ai.timeutils import parse_timestamp

NAMES = {
    "AAPL":"Apple", "ABBV":"AbbVie", "AMD":"Advanced Micro Devices",
    "AMZN":"Amazon", "CAT":"Caterpillar", "COST":"Costco", "CVX":"Chevron",
    "DIS":"Disney", "HD":"Home Depot", "JPM":r"JP\s?Morgan",
    "KO":r"Coca[- ]Cola", "LMT":"Lockheed Martin", "MA":"Mastercard",
    "MSFT":"Microsoft", "NVDA":"Nvidia", "PEP":"PepsiCo", "PFE":"Pfizer",
    "UNH":r"United\s?Health(?:care| Group)?", "UPS":"United Parcel Service",
    "WMT":"Walmart", "XOM":r"Exxon(?:Mobil)?",
}
PATTERNS = {s:re.compile(r"\b(?:"+name+r")\b",re.I) for s,name in NAMES.items()}


def scan(rows, names):
    for row in rows:
        tags = set(row["symbols"])
        for symbol, pattern in PATTERNS.items():
            if symbol in names and pattern.search(row["headline"]):
                yield symbol, ("direct" if symbol in tags else
                               "other_watchlist" if tags & names else "outside")


def retrieve(market, start, end):
    params = dict(start=start,end=end,limit=50,sort="desc",include_content="false")
    seen, tokens = {}, set()
    for _ in range(150):
        page = market._get("/v1beta1/news?"+urlencode(params))
        for row in page["news"]:
            if parse_timestamp(start)<=parse_timestamp(row["created_at"])<parse_timestamp(end):
                seen.setdefault(str(row["id"]),row)
        token = page.get("next_page_token")
        if not token:
            return list(seen.values())
        if token in tokens:
            raise ValueError("Repeated page token")
        tokens.add(token)
        params["page_token"] = token
    raise ValueError("Incomplete interval")


if __name__ == "__main__":
    settings = Settings.from_env()
    market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,timeout=10)
    names = set(watchlist(Path.cwd()))
    rows = retrieve(market,"2026-12-28T08:00:00Z","2026-12-29T08:00:00Z")
    counts = Counter(scan(rows,names))
    print(len(rows), "unique stories", sum(counts.values()), "story-company pairs")
    for group in ("direct","other_watchlist","outside"):
        print(group,{s:n for (s,g),n in counts.items() if g==group})
    print("updated after interval",sum(parse_timestamp(r["updated_at"])>=parse_timestamp(
          "2026-12-29T08:00:00Z") for r in rows))
