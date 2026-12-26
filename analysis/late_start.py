"""Replay two observed worker checks against the nine archived short mornings."""
from math import ceil
import json
from pathlib import Path

from analysis.short_session import quote_status, read
from analysis.short_session import ROOT

DATES = ("2023-07-03", "2023-11-24", "2024-07-03", "2024-11-29", "2024-12-24",
         "2025-07-03", "2025-11-28", "2025-12-24", "2026-11-27")


def opportunities(legs, start, delays):
    if len(legs) != 2 or any(len(leg) != 600 for leg in legs):
        raise ValueError("Expected two ten-minute quote grids")
    if start < 0 or len(delays) != 2 or not 0 <= delays[0] < delays[1]:
        raise ValueError("Expected ordered trial check delays")
    checks = [ceil(start + d) for d in delays]
    return [i + 5 < 600 and all(leg[t] == "ok" for leg in legs for t in (i, i+5))
            for i in checks]


def main():
    delays = json.loads(Path(__file__).with_name("late_start_delays.json").read_bytes())
    if len(delays) != 30:
        raise ValueError("Expected 30 timing pairs")
    for day in DATES:
        for symbol in ("DBC", "SPY"):
            if not (ROOT / f"iex-{day}-{symbol}.json").is_file():
                raise ValueError("Run analysis.short_session to capture historical quotes first")
    plan = read("config/paper_trial_v1.json")
    grids = [quote_status(None, day, plan) for day in DATES]
    for start in (0, 300, 480, 540):
        results = [opportunities(grid, start, delay) for grid in grids for delay in delays]
        print(start, len(results), "first", sum(a for a,b in results),
              "either", sum(a or b for a,b in results), "both", sum(a and b for a,b in results))


if __name__ == "__main__":
    main()
