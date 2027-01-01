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


def summary(records, elapsed, screen=False, *, origin=START):
    earliest = {}
    seen = set()
    first = {k: {} for k in LABELS}
    by_order = [dict(pairs=0, standard=0, tied=0, hour=0) for _ in LABELS]
    failed = 0
    query = None
    for record in records:
        slot = record["slot"]
        start = origin + slot*STEP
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
        by_order[slot % 2]["pairs"] += 1
        for label in LABELS:
            for title in record["hits"][label]:
                if screen and (title not in earliest or slot < earliest[title][0]):
                    # Standard wins same-slot ties. Never substitute a later copy.
                    score = record.get("scores", {}).get(label, {}).get(title)
                    earliest[title] = slot, score, record.get("classifier")
                first[label][title] = min(slot, first[label].get(title, slot))
    a, b = (first[k].keys() for k in LABELS)
    for title in a | b:
        standard, hour = (first[k].get(title, COUNT) for k in LABELS)
        winner = "tied" if standard == hour else "standard" if standard < hour else "hour"
        by_order[min(standard, hour) % 2][winner] += 1
    if screen:
        groups = {}
        for title, (slot, score, version) in earliest.items():
            source = "Both" if all(first[k].get(title) == slot for k in LABELS) else (
                "One-hour" if first["hour"].get(title) == slot else "Standard")
            key = (source, str(version) if score is not None else "Unscored")
            row = groups.setdefault(key, {"First search": source, "Classifier": key[1],
                                          "Titles": 0, "Mapped": 0, "Directional": 0})
            row["Titles"] += 1
            if score is None:
                row["Mapped"] = row["Directional"] = None
            else:
                for field in ("mapped", "directional"):
                    if type(score[field]) is not bool:
                        raise ValueError("Invalid headline score")
                    row[field.title()] += score[field]
        return [groups[k] for k in sorted(groups)]
    return dict(paired=len(seen)-failed, excluded=failed, missed=elapsed-len(seen),
                standard_only=len(a-b), hour_only=len(b-a), both=len(a&b), by_order=by_order)


def closed_slots(root, now, screen=False):
    elapsed = max(0, min(COUNT, (now-START)//STEP))
    records = []
    for slot in range(elapsed):
        path = root / ROOT / f"{slot:03}.json"
        if path.exists():
            record = load(path)
            if record["slot"] != slot:
                raise ValueError("Wrong slot")
            records.append(record)
    return elapsed, summary(records, elapsed, screen)


def render_pairs(root, database=None):
    import streamlit as st
    with st.expander("World news | Does a shorter search find fresher headlines?"):
        st.caption("December 29 to 30, 2026 UTC. Every ten minutes the standard RSS search "
                   "and a one-hour search alternate which goes first. Only closed intervals count.")
        try:
            now = utc_now()
            n, stats = closed_slots(root, now)
            st.progress(n/COUNT, text=f"{n} of {COUNT} intervals closed")
            st.write(f"Valid pairs {stats['paired']} | Excluded {stats['excluded']} | Missed {stats['missed']}")
            if stats["paired"]:
                left, middle, right = st.columns(3)
                left.metric("Standard only", stats["standard_only"])
                middle.metric("Both", stats["both"])
                right.metric("One-hour only", stats["hour_only"])
                st.markdown("**Which search found each headline first?**")
                st.table([{
                    "Search run first": label,
                    "Valid pairs": row["pairs"],
                    "Standard earlier or alone": row["standard"],
                    "Same interval": row["tied"],
                    "One-hour earlier or alone": row["hour"],
                } for label, row in zip(("Standard", "One-hour"), stats["by_order"])])
                st.caption("Each title counts once in its earliest valid interval. "
                           "Compare both rows to check whether the lead depends on search order.")
            st.caption("Unique headline text received within 15 minutes of publication. "
                       "Failed or slow pairs are excluded. Coverage alone does not predict returns.")
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            st.warning("Cannot verify the stored news comparison.")

        if st.checkbox("How many fresh headlines generated a directional prediction?"):
            try:
                _, rows = closed_slots(root, now, screen=True)
                if rows:
                    st.table(rows)
                    st.caption("First valid observation per title, using the standard copy for ties. "
                               "Unscored titles lack a recorded assessment. Direction is measured "
                               "before liquidity checks. These research signals cannot place orders.")
                else:
                    st.info("Waiting for fresh headlines.")
            except (OSError, KeyError, TypeError, ValueError, AttributeError):
                st.warning("Cannot verify the headline scores.")

        if database is not None and st.checkbox("Compare with the trader's recorded headlines"):
            import sqlite3
            from .world_news_overlap import audit
            try:
                report = audit(root, Path(database), now)
                st.table([{
                    "First found by": label,
                    "Already recorded": row["already_recorded"],
                    "Within 15 min": row["later_within_15m"],
                    "Pending": row["pending"],
                    "Unmatched": row["unmatched_after_15m"],
                    "Unmatched with full polling": report["unmatched_with_full_polling"][key],
                } for key, label in (("standard", "Standard"), ("hour", "One-hour"), ("both", "Both"))
                  for row in [report["first_detection"][key]]])
                st.caption(f"{report['fully_polled_windows']} of {report['completed_windows']} completed "
                           "15-minute windows had a successful, nonempty world news poll in every "
                           "five-minute interval. The last column is a subset of unmatched titles. "
                           "Exact normalized titles can miss differently worded coverage of the same story.")
                scores = report["unmatched_scores"]
                if scores:
                    st.markdown("**What did the extra headlines predict?**")
                    st.table([{"First search": {"standard":"Standard","hour":"One-hour","both":"Both"}[r["source"]],
                               "Classifier":r["classifier"], "Scored":r["scored"], "Mapped":r["mapped"],
                               "Novelty check only":r["novelty_only"], "Directional":r["directional"]}
                              for r in scores])
                    missing = sum(report["unmatched_with_full_polling"].values())-sum(r["scored"] for r in scores)
                    st.caption(f"Only unmatched titles with full polling. {missing} lacked a first-observation "
                               "score and are excluded. The novelty column counts mapped titles blocked "
                               "solely for lack of new information. Passing that check would still require "
                               "direction and liquidity checks.")
            except (sqlite3.Error, OSError, KeyError, TypeError, ValueError, AttributeError):
                st.warning("Could not verify the trader's headline history.")
