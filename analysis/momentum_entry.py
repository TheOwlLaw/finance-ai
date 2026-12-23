"""Matched IEX and SIP asks at the first eligible five-second recheck."""
import json
from datetime import timedelta
from pathlib import Path
from statistics import median
import sys
from urllib.parse import urlencode
from finance_ai.insider_experiment import daily_prices

from finance_ai.open_feed_check import (SYMBOLS, compare, boundary, clients, digest,
                                        parse_timestamp, MissingQuote, load, store)


def first_pair(legs, skew, lag=5):
    size = len(legs["DBC"]["status"])
    if not 0 < lag < size or any(len(legs[s][k]) != size for s in SYMBOLS
                                for k in ("status", "observations")):
        raise ValueError("Incomplete sample grid")
    def valid(i):
        if any(legs[s]["status"][i] != "ok" for s in SYMBOLS):
            return False
        stamps = [parse_timestamp(legs[s]["observations"][i][2]) for s in SYMBOLS]
        return (max(stamps)-min(stamps)).total_seconds() <= skew
    return next((i for i in range(lag, size) if valid(i-lag) and valid(i)), None)


def raw_opens(market, dates, folder):
    query = dict(symbols=",".join(SYMBOLS), start=min(dates), end=max(dates)+"T15:00:00Z",
                 timeframe="1Day", feed="sip", adjustment="raw", limit=10000)
    dest = folder/("opens-"+digest(query)+".json")
    if not dest.exists():
        page = market._get("/v2/stocks/bars?"+urlencode(query))
        if page.get("next_page_token"):
            raise ValueError("Incomplete opening prices")
        store(dest, dict(query=query, bars=page["bars"]))
    record = load(dest)
    if record["query"] != query:
        raise ValueError("Wrong opening prices")
    return {s: daily_prices(record["bars"][s]) for s in SYMBOLS}


def relative_open(iex, bars, date):
    def change(symbol):
        return iex[symbol]["observations"][0][1]/bars[symbol][date]["o"]-1
    return 10000*(change("DBC")-change("SPY"))


def matches_plan(saved, raw):
    plan = json.loads(raw)
    if saved == digest(plan):
        return True
    # Older Windows captures decoded the UTF-8 description using cp1252.
    try:
        legacy = json.loads(raw.decode("cp1252"))
    except (UnicodeError, ValueError):
        return False
    return (saved == digest(legacy) and
            {**legacy, "limitations": plan["limitations"]} == plan)


def read_capture(path):
    data = json.loads(path.read_bytes())
    raw = Path("config/paper_trial_v1.json").read_bytes()
    plan = json.loads(raw)
    if (path.stem != "opening-quotes-"+digest(data)[:16] or not matches_plan(data["plan"], raw)
            or data["feed"] != "iex" or data["lag"] != 5):
        raise ValueError("Unexpected source")
    return data, plan


def run(path):
    data, plan = read_capture(path)
    _, market = clients()
    folder = Path("research_runs/momentum-entry-match")
    folder.mkdir(exist_ok=True)
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"], max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    differences = []
    opening = raw_opens(market, data["days"], folder)
    drifts = []
    for date, row in sorted(data["days"].items()):
        legs = row["legs"]
        second = first_pair(legs, limits["max_skew_seconds"])
        if second is None:
            print(date, "No IEX pair", flush=True)
            continue
        when = parse_timestamp(row["first"])+timedelta(seconds=second)
        iex = {s: {key: [legs[s][key][second]] for key in ("status", "observations")} for s in SYMBOLS}
        drift = relative_open(iex, opening, date)
        drifts.append(drift)
        key = digest([date, when.isoformat(), limits, iex])
        dest = folder/(key+".json")
        if not dest.exists():
            try:
                sip = boundary(market, when, limits, SYMBOLS)
                record = dict(sip=sip)
            except MissingQuote as exc:
                record = dict(sip=None, reason=str(exc))
            store(dest, dict(key=key, **record))
        record = load(dest)
        if record["key"] != key:
            raise ValueError("Different checkpoint")
        result = compare(iex, record["sip"], limits["max_skew_seconds"])
        if result["status"] == "Matched":
            differences.append(result["relative"])
        print(date, second, round(drift, 3), result, record.get("reason", ""), flush=True)
    if drifts:
        print("Eligible", len(drifts), "median drift from open bp", median(drifts))
    if differences:
        print("Matched", len(differences), "median relative bp", median(differences))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
