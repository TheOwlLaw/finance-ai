"""Read-only registered insider basket comparison."""
from statistics import fmean

from .dal_report import comparison_snapshot
from .timeutils import utc_now

NAME = "owner-clusters-20261218"
BENCH = ("SPY", "IWM")
PIN = "43d65e92f847b2c3c08a719fb369861577c1d59955882f1db4e46a99f654e8e6"


def score(days, prices, bps):
    gross = {s: bars[days[-1]]["c"] / bars[days[0]]["o"] for s, bars in prices.items()}
    stocks = sorted(set(gross) - set(BENCH))
    def net(s, cost):
        return gross[s] * (10000 - cost) / (10000 + cost) - 1
    returns = {s: net(s, bps) for s in prices}
    basket = fmean(returns[s] for s in stocks)
    stress = fmean(net(s, 100) for s in stocks)
    return dict(returns=returns, basket=basket, excess={s: basket - returns[s] for s in BENCH},
                stress_excess={s: stress - returns[s] for s in BENCH})


def snapshot(root, now):
    return comparison_snapshot(root, now, "analysis/owner_clusters_registration.json",
                               NAME, PIN, ["CLNE", "FMAO", *BENCH], score)


def render_clusters(root):
    import streamlit as st

    with st.expander("Insider purchases | CLNE and FMAO vs SPY and IWM"):
        st.write("Can an equal investment in both companies beat both benchmarks over five sessions?")
        st.caption("December 21–28, 2026 · Adjusted open to close · 10 bp per side")
        st.warning("Research only. Neither stock passed the opening quote checks in the five prior sessions. No paper orders.")
        try:
            data = snapshot(root, utc_now())
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            st.warning("Unable to verify the registration or price history.")
            return
        n = data["completed"]
        st.progress(n / data["total"], text=f"{n} of {data['total']} sessions measured")
        if n < data["ready"]:
            st.warning("Waiting for prices from completed sessions.")
        st.dataframe([{"Stock": s, "Purchase day": day, "Buyers": count, "Initial weight": "50%",
                       "Return": f"{data['returns'][s]:+.2%}" if n else "Pending"}
                      for s, day, count in (("CLNE", "Dec 18", 3), ("FMAO", "Dec 17", 2))],
                     hide_index=True)
        if n:
            st.caption("Measured through " + data["through"])
            for col, (label, value) in zip(st.columns(3), [
                    ("Basket", data["basket"]), *((s, data["returns"][s]) for s in BENCH)]):
                col.metric(label, f"{value:+.2%}", border=True)
            st.dataframe([{"Benchmark": s, "Basket lead (pp)": round(100 * data["excess"][s], 3),
                           "Lead at 100 bp (pp)": round(100 * data["stress_excess"][s], 3)}
                          for s in BENCH], hide_index=True)
            st.caption("Positive gaps favor the basket. The stress test raises stock costs to 100 bp per side.")
            if n == data["total"]:
                st.write("The basket beat both benchmarks." if min(data["excess"].values()) > 0
                         else "The basket fell short of its two-benchmark goal.")
        if data["next"]:
            st.caption(data["next"].strftime("Next scheduled measurement · %b %d at %H:%M Eastern"))
