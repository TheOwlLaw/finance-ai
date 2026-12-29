"""Offline report for the two-class ownership study."""
from .dal_report import comparison_snapshot
from .timeutils import utc_now

NAME = "fairfax-20261228"
FUNDS = ["UAA", "UA", "SPY", "XLY"]
PIN = "bad3e0b4aecb9aa4f44394f96099defee618830fdcd0e4afd1e56496074b823a"


def score(days, prices, bps):
    gross = {s: prices[s][days[-1]]["c"]/prices[s][days[0]]["o"] for s in FUNDS}
    net = {s: g*(10000-bps)/(10000+bps)-1 for s,g in gross.items()}
    basket = (net["UAA"]+net["UA"])/2
    stress = (gross["UAA"]+gross["UA"])/2*9950/10050-1
    return dict(returns=net, basket=basket,
                excess={s:basket-net[s] for s in FUNDS[2:]},
                stress_excess={s:stress-net[s] for s in FUNDS[2:]},
                passed=len(days)==5 and stress>max(net["SPY"],net["XLY"]))


def snapshot(root, now):
    return comparison_snapshot(root, now, "analysis/fairfax_registration.json",
                               NAME, PIN, FUNDS, score)


def render_fairfax(root):
    import streamlit as st

    with st.expander("Under Armour | UA and UAA vs SPY and XLY"):
        st.write("Fairfax reported $23.3 million in December purchases through subsidiaries. "
                 "The [Form 4](https://www.sec.gov/Archives/edgar/data/1336917/000094787126001134/0000947871-26-001134-index.htm) "
                 "also includes two May purchases excluded from this signal.")
        st.caption("December 29 to January 5 | Equal dollars in each class | Research only")
        st.warning("Both classes exceeded the 15 basis point spread limit at 9:35 a.m. Eastern "
                   "on all five prior sessions. Opening prices may overstate achievable returns.")
        try:
            data = snapshot(root, utc_now())
            n = data["completed"]
            st.progress(n / data["total"], text=f"{n} of {data['total']} sessions measured")
            if n < data["ready"]:
                st.warning("Waiting for prices from completed sessions.")
            if not n:
                return
            st.write(f"Through {data['through']} the basket returned {data['basket']:+.2%}.")
            st.dataframe([{"Benchmark": s, "Return": f"{data['returns'][s]:+.2%}",
                           "Basket lead": f"{100*data['excess'][s]:+.2f} pp",
                           "Higher costs": f"{100*data['stress_excess'][s]:+.2f} pp"}
                          for s in ("SPY", "XLY")], hide_index=True)
            st.caption("Adjusted opening to closing prices with 10 basis points per trade. "
                       "Higher costs charge each Under Armour class 50 basis points per trade.")
            if n == data["total"]:
                st.write("Beat both benchmarks at higher costs." if data["passed"]
                         else "Did not beat both benchmarks at higher costs.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            st.warning("Could not verify the registered study or its prices.")
