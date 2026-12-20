"""Fixed-time liquidity comparison for the December 18 Form 4 screen."""
from collections import Counter
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path
from urllib.parse import urlencode

from analysis.form4_constraints import point_reason
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp, utc_now

NAMES = "AKA ASYS ELUT KTTA KWY NBBK NEPH PLUG SMBK VIDA".split()
DAYS = ("11", "14", "15", "16", "17")
OUT = Path("research_runs/form4-midmorning")


def latest(market, when, names=NAMES):
    symbols = list(names) + ["SPY"]
    if market.feed != "sip" or utc_now() < when + timedelta(minutes=16):
        raise ValueError("Need elapsed SIP interval")
    start = when - timedelta(seconds=15)
    query = dict(symbols=",".join(symbols), feed="sip", sort="desc", limit=10000,
                 start=start.isoformat(), end=(when - timedelta(microseconds=1)).isoformat())
    result = {}
    seen = set()
    while True:
        page = market._get("/v2/stocks/quotes?" + urlencode(query))
        for symbol, rows in page["quotes"].items():
            if symbol not in symbols:
                raise ValueError("Unexpected ticker")
            for row in rows:
                t = parse_timestamp(row["t"])
                if not start <= t < when:
                    raise ValueError("Outside sample")
                if symbol in result:
                    if t > parse_timestamp(result[symbol]["t"]):
                        raise ValueError("Unsorted quotes")
                else:
                    result[symbol] = row
        token = page.get("next_page_token")
        if not token:
            return result
        if token in seen or len(seen) >= 20:
            raise ValueError("Incomplete pagination")
        seen.add(token)
        query["page_token"] = token


def normalize(row):
    if not row or not all(isfinite(row[k]) and row[k] > 0 for k in ("bp", "ap", "bs", "as")) or row["bp"] > row["ap"]:
        return {"error": "unavailable"}
    return dict(time=row["t"], bid=row["bp"], ask=row["ap"])


def checks(market, day, clock):
    when = datetime.fromisoformat("2026-12-" + day + "T" + clock).replace(tzinfo=NY)
    path = OUT / when.strftime("%Y%m%d-%H%M.json")
    if not path.exists():
        store(path, dict(when=when.isoformat(), feed="sip", symbols=NAMES, quotes=latest(market, when)))
    data = load(path)
    if data["when"] != when.isoformat() or data["feed"] != "sip" or data["symbols"] != NAMES:
        raise ValueError("Archive parameters changed")
    pair = {s: normalize(data["quotes"].get(s)) for s in NAMES + ["SPY"]}
    return {s: point_reason(pair, s, when) for s in NAMES}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    _, market = clients()
    totals = [Counter(), Counter()]
    passes = Counter()
    for day in DAYS:
        a, b = [checks(market, day, t) for t in ("10:30", "15:50")]
        totals[0].update(a.values())
        totals[1].update(b.values())
        passes.update(s for s in NAMES if a[s] == b[s] == "pass")
        print(day, totals, passes, flush=True)
    print("Dec 18", checks(market, "18", "10:30"))
