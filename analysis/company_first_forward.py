"""Observe only. Separate results because other news searches can overlap."""
from datetime import timedelta
from pathlib import Path
from time import sleep
import sys

from analysis.company_first_rss import END, parse_timestamp, review, utc_now
from analysis.praise_forward import events, measure

BASE = Path("research_runs/company-first-forward-v1")
START = parse_timestamp("2026-12-29T13:10Z")


DELAYED_BASE = Path("research_runs/company-first-delayed-v1")
DELAYED_START = parse_timestamp("2026-12-29T13:20Z")


def results(root, rows, now, write=False, *, delayed=False):
    start = DELAYED_START if delayed else START
    age_limit = timedelta(minutes=60 if delayed else 15)
    reports = (
        dict(symbol=r["Company"], observed=r["Received"], published=r["Published"],
             url=r["Source"], headline=r["Headline"], speaker=r["Speaker"])
        for r in rows if start <= parse_timestamp(r["Published"]) < END
        and parse_timestamp(r["Received"]) < END
        and (not delayed or parse_timestamp(r["Received"]) - parse_timestamp(r["Published"]) > timedelta(minutes=15))
    )
    folder = DELAYED_BASE if delayed else BASE
    return measure(root / folder, events(reports, now, max_age=age_limit), now, write)


if __name__ == "__main__":
    root = Path.cwd()
    while utc_now() < END + timedelta(days=7):
        try:
            now = utc_now()
            _, rows = review(root, now)
            for delayed in (False, True):
                tracked = results(root, rows, now, True, delayed=delayed)
                print(now, len(tracked), "delayed" if delayed else "fresh", flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
