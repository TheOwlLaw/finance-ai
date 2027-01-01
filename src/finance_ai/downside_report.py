"""Read-only SPY versus QQQ trial."""
from .dal_report import comparison_snapshot
from .timeutils import utc_now

PIN = "12cf1899772c5da3a7134b7c2bdb4b58318adae224933938327e8cf362a33157"
NAME = "downside-dec24"
FUNDS = ("QQQ", "SPY")
SOURCE = "analysis/downside_dec24.json"


def score(days, prices, bps):
    def net(s):
        return prices[s][days[-1]]["c"] / prices[s][days[0]]["o"] * (10000-bps)/(10000+bps)-1
    returns = {s: net(s) for s in FUNDS}
    return dict(returns=returns, spy_minus_qqq=returns["SPY"]-returns["QQQ"])


def snapshot(root, now):
    return comparison_snapshot(root, now, SOURCE, NAME, PIN, FUNDS, score)


def render_downside(root):
    import streamlit as st
    with st.expander("Will SPY beat QQQ over 21 sessions?"):
        st.caption("December 24 to January 26 · Simulated from opening to closing prices "
                   "with 0.10% per side. No orders. A win here only matches SPY.")
        try:
            data = snapshot(root, utc_now())
        except (ValueError, OSError, KeyError, TypeError, ArithmeticError, AttributeError):
            st.warning("Unable to verify the SPY and QQQ comparison.")
            return
        n = data["completed"]
        if n < data["ready"]:
            st.warning("Waiting for prices from completed sessions.")
        if n:
            gap = data["spy_minus_qqq"]
            st.write(f"Through {data['through']} · {n} of {data['total']} sessions · "
                     f"SPY {data['returns']['SPY']:+.2%} · QQQ {data['returns']['QQQ']:+.2%}")
            st.metric("SPY lead in percentage points", f"{gap*100:+.3f}")
            if n == data["total"]:
                st.write("Forecast correct" if gap > 0 else "Forecast missed")
        if data["next"]:
            st.caption(data["next"].strftime("Next measurement due %b %d at %H:%M %Z"))
