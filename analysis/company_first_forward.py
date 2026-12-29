"""Observe only. Separate results because other news searches can overlap."""
from datetime import timedelta
from pathlib import Path
from time import sleep
import sys

from analysis.company_first_rss import END, parse_timestamp, review, utc_now
from analysis.praise_forward import events, measure

BASE = Path("research_runs/company-first-forward-v1")
START = parse_timestamp("2026-12-29T13:10Z")


def results(root, rows, now, write=False):
    reports = (
        dict(symbol=r["Company"], observed=r["Received"], published=r["Published"],
             url=r["Source"], headline=r["Headline"], speaker=r["Speaker"])
        for r in rows if START <= parse_timestamp(r["Published"]) < END
        and parse_timestamp(r["Received"]) < END
    )
    return measure(root / BASE, events(reports, now), now, write)


if __name__ == "__main__":
    root = Path.cwd()
    while utc_now() < END + timedelta(days=7):
        try:
            now = utc_now()
            _, rows = review(root, now)
            print(now, len(results(root, rows, now, True)), "eligible", flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
