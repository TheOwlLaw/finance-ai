"""Prospective paired timing check on the 19 remaining registered analyst sessions."""
from datetime import timedelta
from math import isfinite
from pathlib import Path
from statistics import mean

from analysis import late_target_study as study, late_targets
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

FIRST = "2026-12-30"
OFFSETS = range(5, 15)


def compare(day, raw, basket, minutes):
    date = day["date"]
    opened = study.stamp(day, "open")
    base = late_targets.score(raw, basket, date)["net_excess_pp"]
    names = set(basket) | {"SPY"}
    if not basket or "SPY" in basket or set(minutes) != names:
        raise ValueError("Unexpected basket")
    prices = {}
    for symbol in names:
        bar, = raw[symbol]
        prices[symbol] = {}
        for row in minutes[symbol]:
            offset = (parse_timestamp(row["t"])-opened).total_seconds()/60
            price = float(row["o"])
            if (offset not in OFFSETS or offset in prices[symbol] or not isfinite(price)
                    or price <= 0 or not bar["l"] <= price <= bar["h"]):
                raise ValueError("Invalid minute")
            prices[symbol][offset] = price
        if set(prices[symbol]) != set(OFFSETS):
            raise ValueError("Incomplete window")
    gaps = []
    for offset in OFFSETS:
        shifted = {s:[dict(raw[s][0],o=prices[s][offset])] for s in names}
        gaps.append(late_targets.score(shifted, basket, date)["net_excess_pp"])
    return dict(open_pp=base, window_pp=mean(gaps), change_pp=mean(gaps)-base)


def measurement(root, day, publish):
    date = day["date"]
    folder = root/"research_runs/late-targets-v1"
    call = load(folder/(date+".call.json"))
    saved = load(folder/(date+".score.json"))
    basket = sorted(call["records"])
    source = digest([study.PIN, call, saved, list(OFFSETS), "sip"])
    path = root/"research_runs/late-target-timing-v1"/(date+".json")
    if not path.exists():
        if publish is None:
            return None
        _, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        opened = study.stamp(day, "open")
        minutes = market.adjusted_minutes_batch([*basket,"SPY"],
                    (opened+timedelta(minutes=5)).isoformat(),
                    (opened+timedelta(minutes=15,microseconds=-1)).isoformat())
        compare(day, saved["raw"], basket, minutes)
        publish(path, dict(source=source, minutes=minutes))
    data = load(path)
    if data["source"] != source:
        raise ValueError("Timing source changed")
    return compare(day, saved["raw"], basket, data["minutes"])


def report(root, publish=None):
    now = utc_now()
    rows = []
    for day, cutoff in study.schedule(root):
        if day["date"] < FIRST:
            continue
        values = None
        try:
            status, _ = study.session(root/"research_runs/late-targets-v1", day, cutoff, now)
            if status == "scored":
                values = measurement(root, day, publish)
                if values is None:
                    status = "awaiting minutes"
        except Exception as exc:
            status = "unverified " + type(exc).__name__
        rows.append(dict(session=day["date"], status=status, **(values or {})))
    if len(rows) != 19:
        raise ValueError("Incorrect follow-up calendar")
    return rows


def render(root):
    import streamlit as st
    st.write("**Does a later entry improve analyst forecasts?**")
    st.caption("December 30 to January 27. Each qualifying day compares the open with "
               "the average of ten synchronized entries from 9:35 to 9:44 Eastern. "
               "Both use the same closing prices and costs. Simulated prices only.")
    rows = report(root)
    scored = [r for r in rows if r["status"] == "scored"]
    st.caption(f"{len(scored)} paired days across 19 planned sessions. "
               "Positive changes favor later entries. Each day counts once.")
    if scored:
        for col, key, title in zip(st.columns(3), ("open_pp","window_pp","change_pp"),
                                  ("Open vs SPY","Later vs SPY","Change")):
            col.metric(title, f"{mean(r[key] for r in scored):+.3f} pp")
    if any(r["status"].startswith("unverified") for r in rows):
        st.warning("Some days could not be verified and are excluded from the averages.")
    if st.checkbox("Show timing study sessions"):
        st.dataframe(rows, hide_index=True, width="stretch")


if __name__ == "__main__":
    from analysis.forecast_watch import publish
    from collections import Counter
    from time import sleep
    import sys
    while utc_now() < parse_timestamp("2027-02-04T00:00:00Z"):
        rows = report(Path.cwd(), publish)
        print(utc_now(), Counter(r["status"] for r in rows), flush=True)
        if "--watch" not in sys.argv or all(r["status"] in ("scored","no_match","missed") for r in rows):
            break
        sleep(900)
