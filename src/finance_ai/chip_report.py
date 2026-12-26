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
    def with_context(days, prices, bps):
        original = score(days, prices, bps)
        if len(days) == 5:
            original["last_three"] = score(days[2:], prices, bps)["excess"]
        return original
    return comparison_snapshot(root, now, "analysis/chip_forward_registration.json",
                               NAME, PIN, FUNDS, with_context)


def render_chip(root):
    import streamlit as st

    with st.expander("Nvidia | Export policy forecast"):
        st.write("The forecast is that Nvidia will trail both the semiconductor fund SOXX and the broad market fund SPY.")
        st.caption("December 23–30, 2026 · First open to fifth close · 0.10% per side · Research only")
        st.caption("Dec 26 review · The [Congressional Record](https://www.govinfo.gov/content/pkg/CREC-2026-12-21/pdf/CREC-2026-12-21.pdf#page=132) records passage of S. 6088. The [Dec 25 article](https://www.finanzen.ch/nachrichten/aktien/nvidia-aktie-trump-unterzeichnet-gesetz-gegen-chip-exporte-nach-china-trotz-bedenken-1036852887) describes intent to sign. The forecast predates that article.")
        from .chip_evidence import references
        from .config import Settings
        import sqlite3
        try:
            matches = references(Settings.from_env(root).database_path)
            if matches:
                for seen, url in matches:
                    st.caption(f"[White House reference]({url}) · First captured {seen}. Review the text before inferring enactment.")
            else:
                st.caption("No matching White House reference in the local archive. Coverage may be incomplete.")
        except (OSError, ValueError, sqlite3.Error):
            st.caption("Local White House archive unavailable.")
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
        if n >= 2:
            st.caption("Dec 26 research review · In 89 separate historical windows with at least the Dec 24 two-session leads, Nvidia ended behind both funds only 3 times. The threshold was chosen after seeing the lead.")
            if "last_three" in data:
                st.write("Dec 28 open to Dec 30 close · Separate from the five-session score")
                st.write(" · ".join(f"NVDA vs {s} {gap*100:+.2f} pp" for s, gap in data["last_three"].items()))
        if data["next"]:
            st.caption(data["next"].strftime("Next scheduled measurement on %b %d at %H:%M %Z"))
        st.caption("Historical context · Nvidia trailed both funds in 185 of 501 five-session periods. "
                   "A single result cannot establish whether the news predicted the move.")
