"""Secondary raw quote diagnostic for the December filing studies. No orders."""
from datetime import datetime, timedelta
from pathlib import Path
import argparse
from time import sleep

from analysis.form4_midmorning import latest, normalize
from finance_ai import cluster_report, dal_report, weekly_report
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.form4_liquidity import inspect
from finance_ai.strategy_experiment import NY, digest
from finance_ai.timeutils import utc_now

GROUPS = ((("DAL",), ("JETS",)), (("CLNE", "FMAO"), ("IWM",)), (("DRI",), ("XLY", "WGO")))
NAMES = sorted({s for stocks, refs in GROUPS for s in (*stocks, *refs)})
OUT = Path("research_runs/filing-quotes-v2")


def report(first, last=None):
    results = {}
    for stocks, refs in GROUPS:
        symbols = (*stocks, *refs, "SPY")
        points = [first] if last is None else [first, last]
        failed = []
        for label, point in zip(("entry", "exit"), points):
            for s in symbols:
                spread, valid = inspect(point[s], point["SPY"])
                if not valid:
                    failed.append((label, s, None if spread is None else round(spread, 2)))
        row = results[refs[0]] = dict(failed=failed)
        if last is None or any("error" in p[s] for p in points for s in symbols):
            continue
        returns = {s: last[s]["bid"] / first[s]["ask"] - 1 for s in symbols}
        basket = sum(returns[s] for s in stocks) / len(stocks)
        row["diagnostic_only"] = bool(failed)
        row["excess_bp"] = {b: round((basket - returns[b]) * 10000, 2) for b in (*refs, "SPY")}
    return results


def snapshot(market, when):
    if utc_now() < when + timedelta(minutes=16):
        return None
    path = OUT / when.strftime("%Y%m%d-%H%M.json")
    if not path.exists():
        raw = latest(market, when, NAMES)
        quotes = {s: normalize(raw.get(s)) for s in [*NAMES, "SPY"]}
        path.parent.mkdir(parents=True, exist_ok=True)
        store(path, dict(when=when.isoformat(), quotes=quotes))
    data = load(path)
    if data["when"] != when.isoformat():
        raise ValueError("Quote time mismatch")
    return data["quotes"]


def refresh(rehearsal=False):
    broker, market = clients()
    if rehearsal:
        calendar = broker.calendar("2026-12-18", "2026-12-18")
        print("Same-day rehearsal only")
    else:
        records = []
        for name, pin in (("dal_owner", dal_report.PIN), ("owner_clusters", cluster_report.PIN),
                          ("revision_pair", weekly_report.PIN)):
            record = load(Path(__file__).with_name(name + "_registration.json"))
            if digest(record) != pin:
                raise ValueError("Registration changed")
            records.append(record["calendar"])
        calendar = records[0]
        if any(c != calendar for c in records[1:]) or calendar != broker.calendar(calendar[0]["date"], calendar[-1]["date"]):
            raise ValueError("Calendar changed")

    def at(day, key):
        return datetime.fromisoformat(day["date"] + "T" + day[key]).replace(tzinfo=NY)

    first = snapshot(market, at(calendar[0], "open") + timedelta(minutes=5))
    last = snapshot(market, at(calendar[-1], "close") - timedelta(minutes=5))
    status = "waiting" if first is None else "entered" if last is None else "complete"
    result = dict(status=status, calendar=digest(calendar), feed="sip",
                  comparison=report(first, last) if first else {})
    if first and not rehearsal:
        path = OUT / (status + ".json")
        if not path.exists():
            store(path, result)
        if digest(load(path)) != digest(result):
            raise ValueError("Archived comparison changed")
    return result


def prior_week():
    broker, market = clients()
    sessions = broker.calendar("2026-12-14", "2026-12-18")
    if [d["date"] for d in sessions] != [f"2026-12-{i}" for i in range(14, 19)]:
        raise ValueError("Unexpected sessions")
    for day in sessions:
        when = datetime.fromisoformat(day["date"]+"T"+day["open"]).replace(tzinfo=NY)
        first = snapshot(market, when + timedelta(minutes=5))
        if not first:
            raise ValueError("Incomplete session")
        print(day["date"], {key: row["failed"] for key, row in report(first).items()}, flush=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rehearsal", action="store_true")
    mode.add_argument("--watch", action="store_true")
    mode.add_argument("--prior-week", action="store_true")
    args = parser.parse_args()
    if args.prior_week:
        return prior_week()
    while True:
        try:
            result = refresh(args.rehearsal)
            print(utc_now().isoformat(), result, flush=True)
            if result["status"] == "complete":
                return
        except Exception as exc:
            if not args.watch:
                raise
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
        if not args.watch:
            return
        sleep(900)


if __name__ == "__main__":
    main()
