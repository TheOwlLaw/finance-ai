"""Offline comparison of paired RSS samples."""
from datetime import timedelta
from pathlib import Path

from .afternoon_breadth import load
from .timeutils import parse_timestamp, utc_now

START = parse_timestamp("2026-12-29T05:40:00Z")
STEP = timedelta(minutes=10)
COUNT = 144
ROOT = Path("research_runs/world-news-pairs")
LABELS = ("standard", "hour")


def summary(records, elapsed):
    seen = set()
    hits = {k:set() for k in LABELS}
    failed = 0
    query = None
    for record in records:
        slot = record["slot"]
        start = START + slot*STEP
        anchor = parse_timestamp(record["anchor"])
        end = parse_timestamp(record["end"])
        if (slot in seen or not 0 <= slot < elapsed <= COUNT or
                not start <= anchor < start+STEP or end < anchor
                or query is not None and query != record["query"]):
            raise ValueError("Invalid paired sample")
        query = record["query"]
        seen.add(slot)
        if "error" in record or end-anchor > timedelta(seconds=60) or end >= start+STEP:
            failed += 1
            continue
        for label in LABELS:
            hits[label].update(record["hits"][label])
    a,b = (hits[k] for k in LABELS)
    return dict(paired=len(seen)-failed, excluded=failed, missed=elapsed-len(seen),
                standard_only=len(a-b), hour_only=len(b-a), both=len(a&b))


def closed_slots(root, now):
    elapsed = max(0, min(COUNT, (now-START)//STEP))
    records = []
    for slot in range(elapsed):
        path = root / ROOT / f"{slot:03}.json"
        if path.exists():
            record = load(path)
            if record["slot"] != slot:
                raise ValueError("Wrong slot")
            records.append(record)
    return elapsed, summary(records, elapsed)


def render_pairs(root):
    import streamlit as st
    with st.expander("World news | Does a shorter search find fresher headlines?"):
        st.caption("December 29 to 30, 2026 UTC. Every ten minutes the standard RSS search "
                   "and a one-hour search alternate which goes first. Only closed intervals count.")
        try:
            n, stats = closed_slots(root, utc_now())
            st.progress(n/COUNT, text=f"{n} of {COUNT} intervals closed")
            st.write(f"Valid pairs {stats['paired']} ? Excluded {stats['excluded']} ? Missed {stats['missed']}")
            if stats["paired"]:
                left, middle, right = st.columns(3)
                left.metric("Standard only", stats["standard_only"])
                middle.metric("Both", stats["both"])
                right.metric("One-hour only", stats["hour_only"])
            st.caption("Unique headline text received within 15 minutes of publication. "
                       "Failed or slow pairs are excluded. Coverage alone does not predict returns.")
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            st.warning("Cannot verify the stored news comparison.")
