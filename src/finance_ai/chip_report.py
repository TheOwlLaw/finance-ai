"""Offline Nvidia export-policy study for the research dashboard."""
from .dal_report import comparison_snapshot
from .timeutils import utc_now

PIN = "ccf419d125ec5a222f40011dfc6aa925783f9bec7a22934db18bccf5e010da31"
NAME = "chip-policy-forward-v1"
FUNDS = ("NVDA", "SOXX", "SPY")


def score(days, prices, bps):
    net = {s: prices[s][days[-1]]["c"] / prices[s][days[0]]["o"]
           * (10000-bps)/(10000+bps) - 1 for s in FUNDS}
    excess = {s: net["NVDA"] - net[s] for s in FUNDS[1:]}
    return dict(returns=net, excess=excess,
                trails_both=all(x < 0 for x in excess.values()) if len(days) == 5 else None)


def snapshot(root, now):
    return comparison_snapshot(root, now, "analysis/chip_forward_registration.json",
                               NAME, PIN, FUNDS, score)


def render_chip(root):
    import streamlit as st

    with st.expander("Nvidia | Export policy forecast"):
        st.write("The forecast is that Nvidia will trail both the semiconductor fund SOXX and the broad market fund SPY.")
        st.caption("December 23–30, 2026 · First open to fifth close · 0.10% per side · Research only")
        try:
            data = snapshot(root, utc_now())
        except (ValueError, KeyError, TypeError, OSError):
            st.warning("The registration or price records could not be verified.")
            return
        n = data["completed"]
        if n and "delay_minutes" in data:
            st.caption(f"Price check started {data['delay_minutes']} min after the scheduled "
                       "check time, 16 minutes after the latest measured close.")
        st.progress(n / data["total"], text=f"{n} of {data['total']} sessions measured")
        if n < data["ready"]:
            st.warning("Waiting for missing price records. Any figures below are incomplete.")
        if n:
            st.caption(f"Through {data['through']} · Adjusted returns after modeled costs")
            for column, symbol in zip(st.columns(3), FUNDS):
                column.metric(symbol, f"{data['returns'][symbol]:+.2%}")
            st.write("Nvidia minus each benchmark")
            st.write("   ·   ".join(f"{s} {gap*100:+.2f} pp" for s, gap in data["excess"].items()))
            if data["trails_both"] is not None:
                st.write("Prediction matched" if data["trails_both"] else "Prediction did not match")
        if data["next"]:
            st.caption(data["next"].strftime("Next scheduled measurement on %b %d at %H:%M %Z"))
        st.caption("Historical context · Nvidia trailed both funds in 185 of 501 five-session periods. "
                   "A single result cannot establish whether the news predicted the move.")
