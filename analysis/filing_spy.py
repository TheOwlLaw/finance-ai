"""Exploratory stock vs SPY quotes. Never overrides the full filing screen."""
from datetime import timedelta
from math import isfinite
from pathlib import Path

from analysis.owner_quotes import GROUPS, OUT, inspect, load, report
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now
from finance_ai.weekly_report import PIN


def compare(first, last=None):
    full = report(first, last)
    rows = {}
    for stocks, refs in GROUPS:
        symbols = (*stocks, "SPY")
        failed = [s for s in symbols if not inspect(first[s], first["SPY"])[1]]
        row = rows[" + ".join(stocks)] = dict(
            full_failures=full[refs[0]]["failed"], entry_failures=failed)
        if failed:
            continue

        def premium(s):
            q = first[s]
            return (q["ask"] - q["bid"]) / (q["ask"] + q["bid"])

        def relative_bp(metric):
            return round(10000 * (sum(map(metric, stocks)) / len(stocks) - metric("SPY")), 2)

        row["extra_ask_cost_vs_mid_bp"] = relative_bp(premium)
        if last is not None:
            row["exit_failures"] = [s for s in symbols if not inspect(last[s], last["SPY"])[1]]
            if not row["exit_failures"]:
                row["excess_bp"] = relative_bp(lambda s: last[s]["bid"] / first[s]["ask"] - 1)
    return rows


def read_sample(when):
    path = OUT / when.strftime("%Y%m%d-%H%M.json")
    if utc_now() < when + timedelta(minutes=16) or not path.exists():
        return None
    data = load(path)
    if data["when"] != when.isoformat():
        raise ValueError("Wrong quote boundary")
    for quote in data["quotes"].values():
        if "error" in quote:
            continue
        age = (when - parse_timestamp(quote["time"])).total_seconds()
        if not (0 < age <= 15 and 0 < quote["bid"] <= quote["ask"] and isfinite(quote["ask"])):
            raise ValueError("Invalid quote")
    return data["quotes"]


if __name__ == "__main__":
    registration = load(Path("analysis/revision_pair_registration.json"))
    if digest(registration) != PIN:
        raise ValueError("Registration changed")
    days = registration["calendar"]
    first = read_sample(stamp(days[0], "open") + timedelta(minutes=5))
    last = read_sample(stamp(days[-1], "close") - timedelta(minutes=5))
    if first is None:
        raise SystemExit("Entry unavailable")
    print("Entry only" if last is None else "Entry and exit", compare(first, last))
