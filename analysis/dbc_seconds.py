"""Sample DBC quote eligibility by second without inferring paired fills."""
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path
from urllib.parse import urlencode

from analysis.dbc_quotes import NY, clients, load, read, store
from finance_ai.timeutils import parse_timestamp

ROOT = Path("research_runs/dbc-window-seconds")


def collect(market, start, seconds, age, symbol, *, separate_window=False):
    if market.feed not in ("sip", "iex"):
        raise ValueError("Unsupported feed")
    folder = ROOT if market.feed == "sip" else ROOT / market.feed
    if separate_window:
        folder = folder / "later" / start.strftime("%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (("" if symbol == "DBC" else symbol+"-") + start.date().isoformat() + ".json")
    query = dict(feed=market.feed, sort="asc", limit=10000,
                 start=(start-timedelta(seconds=age)).isoformat(),
                 end=(start+timedelta(seconds=seconds)).isoformat())
    if not path.exists():
        quotes, seen = [], set()
        while True:
            page = market._get(f"/v2/stocks/{symbol}/quotes?" + urlencode(query))
            quotes.extend(page["quotes"] if page["quotes"] is not None else [])
            token = page.get("next_page_token")
            if not token:
                break
            if token in seen:
                raise ValueError("Repeated quote cursor")
            seen.add(token)
            query["page_token"] = token
        query.pop("page_token", None)
        store(path, dict(query=query, quotes=quotes))
    data = load(path)
    if query != data["query"]:
        raise ValueError("Window changed")
    return data["quotes"]


def sample(quotes, start, seconds, age, spread):
    times = [parse_timestamp(q["t"]) for q in quotes]
    if times != sorted(times):
        raise ValueError("Quote order changed")
    for offset in range(seconds):
        now = start + timedelta(seconds=offset)
        i = bisect_left(times, now) - 1
        if i < 0 or (now-times[i]).total_seconds() > age:
            yield "stale"
            continue
        q = quotes[i]
        bid, ask = q["bp"], q["ap"]
        if not all(isfinite(x) and x > 0 for x in (bid, ask, q["bs"], q["as"])) or ask < bid:
            yield "invalid"
        elif (ask-bid)*20000/(bid+ask) > spread:
            yield "wide"
        else:
            yield times[i]


def combine(a, b, skew):
    for left, right in zip(a, b, strict=True):
        if isinstance(left, str):
            yield "DBC " + left
        elif isinstance(right, str):
            yield "SPY " + right
        elif abs((left-right).total_seconds()) > skew:
            yield "skew"
        else:
            yield "pass"


def missed(flags, interval):
    return sum("pass" not in flags[i::interval] for i in range(interval))


def main():
    import argparse
    from finance_ai.config import Settings
    from finance_ai.providers.alpaca_data import AlpacaMarketData
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-sip", action="store_true", help="Reproduce the earlier seven-session consolidated replay")
    args = parser.parse_args()
    broker, _ = clients()
    settings = Settings.from_env()
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key,
                              "sip" if args.original_sip else settings.alpaca_data_feed)
    print("Replay feed", market.feed, flush=True)
    plan = read("config/paper_trial_v1.json")
    age = plan["max_quote_age_seconds"]
    ROOT.mkdir(exist_ok=True)
    end = "2026-12-22" if args.original_sip else "2026-12-23"
    for day in broker.calendar("2026-12-14", end):
        start = datetime.fromisoformat(day["date"]+"T"+day["open"]).replace(tzinfo=NY)
        start += timedelta(minutes=plan["entry_window_start_minutes_after_open"])
        seconds = 60*(plan["entry_window_end_minutes_after_open"]-plan["entry_window_start_minutes_after_open"])
        def stream(symbol):
            quotes = collect(market, start, seconds, age, symbol)
            return sample(quotes, start, seconds, age, plan["max_spread_bps"])
        flags = list(combine(stream("DBC"), stream("SPY"), plan["max_mark_skew_seconds"]))
        print(day["date"], Counter(flags), {i: missed(flags, i) for i in (60, 87, 159)}, flush=True)


if __name__ == "__main__":
    main()
