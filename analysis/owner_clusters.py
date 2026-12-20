"""Prospective comparison of same-day insider purchase clusters, no orders."""
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
from statistics import fmean
import sys
from time import sleep

from analysis.form4_recover import ARCHIVE, ROOT, LINK, Settings, daily_index, load, store, verified
from finance_ai.form4_forward import clients
from finance_ai.form4_intake import screen
from finance_ai.leadership_forward import evaluate, refresh_registered
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

NAME = "owner-clusters-20261218"
BENCH = ("SPY", "IWM")
PIN = "43d65e92f847b2c3c08a719fb369861577c1d59955882f1db4e46a99f654e8e6"


def clusters(rows, mapping, now):
    by_day = defaultdict(dict)
    seen = set()
    for key, cik, item in rows:
        if key in seen or parse_timestamp(item["checked"]) > now:
            raise ValueError("Duplicate or future filing")
        seen.add(key)
        result = item["result"]
        symbol, owner = result["symbol"], result["owner"]
        if (not owner or not owner.isdigit() or not int(owner) or symbol in BENCH
                or mapping.get(symbol) != {cik} or item.get("mapped") is False):
            continue
        pub = item.get("accepted") or item["published"]
        if parse_timestamp(pub) > parse_timestamp(item["checked"]):
            raise ValueError("Invalid filing timestamps")
        for tx in result["purchases"]:
            if screen(dict(result, purchases=[tx]), pub):
                by_day[symbol, tx["day"]][key] = int(owner)
    picks = defaultdict(dict)
    for (symbol, day), owners in sorted(by_day.items()):
        if len(set(owners.values())) >= 2:
            picks[symbol][day] = dict(accessions=sorted(owners), owners=len(set(owners.values())))
    return dict(picks)


def filings(groups):
    for path in ROOT.glob("*.json"):
        if path.stem in groups:
            item = load(path)
            link = LINK.fullmatch(item["url"])
            if not link or link[2] != path.stem or int(link[1]) not in groups[path.stem]:
                raise ValueError("Bad primary accession")
            yield path.stem, int(link[1]), item
    for path in ARCHIVE.glob("*.json"):
        key = path.stem.split("-")[0]
        if key in groups:
            item = load(path)
            yield key, item["cik"], item


def score(days, prices, bps):
    gross = {s: bars[days[-1]]["c"] / bars[days[0]]["o"] for s, bars in prices.items()}
    stocks = sorted(set(gross) - set(BENCH))
    def net(s, cost):
        return gross[s] * (10000 - cost) / (10000 + cost) - 1
    returns = {s: net(s, bps) for s in prices}
    basket = fmean(returns[s] for s in stocks)
    stress = fmean(net(s, 100) for s in stocks)
    return dict(returns=returns, basket=basket, excess={s: basket - returns[s] for s in BENCH},
                stress_excess={s: stress - returns[s] for s in BENCH})


def register():
    groups, checksum = daily_index(date(2026, 12, 18), Settings.from_env().user_agent)
    if verified(groups) != set(groups):
        raise ValueError("Incomplete recovery")
    mapping = defaultdict(set)
    for row in json.loads(Path("data/ownership_tickers.json").read_bytes()).values():
        mapping[row["ticker"]].add(int(row["cik_str"]))
    rows = list(filings(groups))
    if {k for k, _, _ in rows} != set(groups):
        raise ValueError("Index changed during review")
    selected = clusters(rows, mapping, utc_now())
    if not selected:
        raise ValueError("No clusters")
    plan = dict(first="2026-12-21", last="2026-12-28", sessions=5, feed="sip", orders=False,
                bps=10, issuers=selected, index=checksum,
                rule="At least two distinct direct insider buyers on the same transaction day. "
                     "Equal initial dollars by issuer. Predict outperformance of both SPY and IWM "
                     "from first adjusted open to fifth close. Stress stocks at 100 bp per side.")
    broker, market = clients()
    calendar = broker.calendar(plan["first"], plan["last"])
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((clock - now).total_seconds()) > 30:
        raise ValueError("Clock mismatch")
    print(selected, evaluate(plan, calendar, Path("research_runs") / NAME, market, max(clock, now),
                             funds=[*selected, *BENCH], score=score))


def refresh():
    reg = load(Path(__file__).with_name("owner_clusters_registration.json"))
    if digest(reg) != PIN:
        raise ValueError("Registration changed")
    path = Path("research_runs") / NAME / "registration.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        store(path, reg)
    broker, market = clients()
    plan = reg["plan"]
    return refresh_registered(Path("."), broker, market, plan, NAME, PIN,
                              funds=[*plan["issuers"], *BENCH], score=score)


if __name__ == "__main__":
    if "--register" in sys.argv:
        register()
    else:
        while True:
            try:
                result = refresh()
                print(result, flush=True)
                if result["status"] == "complete":
                    break
            except Exception as exc:
                if "--watch" not in sys.argv:
                    raise
                print(utc_now().isoformat(), type(exc).__name__, flush=True)
            if "--watch" not in sys.argv:
                break
            sleep(900)
