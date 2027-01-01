"""Exploratory quote availability for both registered multi-buyer stocks."""
from collections import Counter
from datetime import datetime
from pathlib import Path

from analysis.form4_midmorning import latest, normalize, point_reason, NY
from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients

NAMES = ["CLNE", "FMAO"]
TIMES = ("09:35", "10:30")


def evaluate(records, when):
    if set(records) - set(NAMES + ["SPY"]):
        raise ValueError("Unexpected symbol")
    pair = {s: normalize(records.get(s)) for s in NAMES + ["SPY"]}
    return tuple(point_reason(pair, s, when) for s in NAMES)


def main():
    broker, market = clients()
    sessions = broker.calendar("2026-12-11", "2026-12-24")
    if len(sessions) != 10:
        raise ValueError("Incomplete calendar")
    totals = {t: Counter() for t in TIMES}
    for session in sessions:
        day = session["date"]
        for clock in TIMES:
            when = datetime.fromisoformat(day+"T"+clock).replace(tzinfo=NY)
            path = Path("research_runs/cluster-hours") / when.strftime("%Y%m%d-%H%M.json")
            if not path.exists():
                publish(path, dict(when=when.isoformat(), feed="sip", names=NAMES,
                                   quotes=latest(market, when, NAMES)))
            data = load(path)
            if (data["when"], data["feed"], data["names"]) != (when.isoformat(), "sip", NAMES):
                raise ValueError("Archive mismatch")
            result = evaluate(data["quotes"], when)
            totals[clock][result] += 1
            print(day, clock, result)
    print(totals)


if __name__ == "__main__":
    main()
