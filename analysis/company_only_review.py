"""Retrospective name-only headline coverage. Never creates forecasts or orders."""
from datetime import timedelta
from pathlib import Path
import re

from finance_ai.company_reports import company_report, directory_index, issuer_key
from finance_ai.official_statements import reports, purchase, suffix_purchase
from finance_ai.official_suffix_timing import LIMITS, MissingQuote, boundary, clients, digest, load, store
from finance_ai.official_suffix_timing import NY, Settings, stamp, parse_timestamp, utc_now

CUTOFF = parse_timestamp("2026-12-29T06:25:00Z")


def candidates(named, explicit, index):
    seen = {}
    for row in sorted(named, key=lambda r: parse_timestamp(r["observed"])):
        at = parse_timestamp(row["observed"])
        if at > CUTOFF:
            continue
        symbols = index.get(issuer_key(row["company"]), set())
        if len(symbols) != 1:
            yield row, None, "no unique directory match"
            continue
        symbol, = symbols
        if not re.fullmatch("[A-Z]{1,5}", symbol) or symbol == "SPY":
            yield row, None, "unsupported"
            continue
        if any(r["symbol"] == symbol and at-timedelta(days=7) <= parse_timestamp(r["observed"]) <= at
               for r in explicit) or (symbol in seen and at-seen[symbol] <= timedelta(days=7)):
            yield row, symbol, "prior or simultaneous coverage"
            continue
        seen[symbol] = at
        yield row, symbol, "candidate"


def grid(row, day):
    pub, at = (parse_timestamp(row[k]) for k in ("published", "observed"))
    end = stamp(day,"close") - timedelta(minutes=5)
    if not pub or not at or pub > at or not stamp(day,"open") <= at < end-timedelta(minutes=1):
        return None
    return at+timedelta(minutes=1), end


def score(symbol, points):
    entry, exit_point = points
    def growth(s):
        return exit_point[s]["bid"]*.999/(entry[s]["ask"]*1.001)
    return 100*(growth(symbol)-growth("SPY"))


def run(root):
    database = Settings.from_env().database_path
    index = directory_index(root/"data/sec_company_tickers.json")
    explicit = reports(database,purchase)+reports(database,suffix_purchase)
    broker, market = clients()
    folder = root/"research_runs/company-only-review"
    folder.mkdir(exist_ok=True, parents=True)
    for row, symbol, status in candidates(reports(database,company_report), explicit, index):
        if status != "candidate":
            print(row["company"], status)
            continue
        date = parse_timestamp(row["observed"]).astimezone(NY).date().isoformat()
        days = broker.calendar(date,date)
        times = grid(row, days[0]) if len(days)==1 and days[0]["date"] == date else None
        if not times or times[-1]+timedelta(minutes=21) > min(utc_now(), CUTOFF):
            print(symbol, "outside completed window")
            continue
        key = digest([row,symbol,LIMITS,[t.isoformat() for t in times]])
        path = folder/(key+".json")
        if not path.exists():
            points, errors = [], {}
            for label, t in zip(("entry","exit"), times):
                try:
                    points.append(boundary(market,t,LIMITS,(symbol,"SPY")))
                except MissingQuote as exc:
                    errors[label] = str(exc)
            store(path,dict(key=key,points=points,errors=errors))
        data = load(path)
        if data["key"] != key:
            raise ValueError("Source mismatch")
        if data.get("errors"):
            print(symbol, date, data["errors"])
            continue
        print(symbol,date,times[0].astimezone(NY).time(),round(score(symbol,data["points"]),3))


if __name__ == "__main__":
    run(Path.cwd())
