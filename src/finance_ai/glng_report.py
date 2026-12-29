"""Verified GLNG study, independent of the order ledger."""
from .dal_report import comparison_snapshot
from .timeutils import utc_now

NAME = "glng-pair-20261223"
PIN = "8450e9888ab09c9d909f782e5fe72b231c68ac040fd2cc1476fc3028244da8e3"
FUNDS = ["GLNG", "SPY", "XLE"]


def score(days, prices, bps):
    gross = {s: prices[s][days[-1]]["c"] / prices[s][days[0]]["o"] for s in FUNDS}
    net = {s: g * (10000 - bps) / (10000 + bps) - 1 for s, g in gross.items()}
    stress = gross["GLNG"] * 9950 / 10050 - 1
    return dict(returns=net, excess={s: net["GLNG"] - net[s] for s in FUNDS[1:]},
                stress_excess={s: stress - net[s] for s in FUNDS[1:]})


def snapshot(root, now):
    return comparison_snapshot(root, now, "analysis/glng_pair_registration.json",
                               NAME, PIN, FUNDS, score)


def rows(data):
    parts = data["session_parts"]
    return [{"Benchmark": s, "Return": f"{data['returns'][s]:+.2%}",
             "GLNG lead": f"{100*data['excess'][s]:+.2f} pp",
             "Market hours": f"{100*(parts['GLNG'][0]-parts[s][0]):+.2f} pp",
             "Overnight": f"{100*(parts['GLNG'][1]-parts[s][1]):+.2f} pp",
             "Higher costs": f"{100*data['stress_excess'][s]:+.2f} pp"}
            for s in FUNDS[1:]]


def render_glng(root):
    import streamlit as st
    with st.expander("Golar LNG | GLNG vs SPY and XLE"):
        st.write("December 24 to 31, 2026 ? [Direct purchase of $675,000]"
                 "(https://www.sec.gov/Archives/edgar/data/1207179/000211734226000004/0002117342-26-000004-index.htm)"
                 " and [indirect purchase of $4,522,000]"
                 "(https://www.sec.gov/Archives/edgar/data/1207179/000170963026000007/0001709630-26-000007-index.htm)")
        st.warning("GLNG failed the prior quote screen. This study uses adjusted prices. No orders were placed.")
        try:
            data = snapshot(root, utc_now())
            n = data["completed"]
            st.progress(n/data["total"], text=f"{n} of {data['total']} sessions measured")
            if n < data["ready"]:
                st.warning("Waiting for delayed prices from completed sessions.")
            if not n:
                return
            st.metric(f"GLNG return through {data['through']}", f"{data['returns']['GLNG']:+.2%}")
            st.dataframe(rows(data), hide_index=True)
            st.caption("Market hours and overnight split the lead into percentage points. "
                       "All positions pay 10 basis points per side. Higher costs raise GLNG alone to 50.")
            if n == data["total"]:
                st.write("GLNG beat both benchmarks at higher costs." if min(data["stress_excess"].values()) > 0
                         else "GLNG did not beat both benchmarks at higher costs.")
            else:
                st.caption("Interim results. The study ends after the fifth close.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            st.warning("Unable to verify the registered study or its prices.")
