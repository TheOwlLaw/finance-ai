"""Read-only XRN study with quote and timing validation."""
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path

from .afternoon_breadth import load
from .form4_liquidity import inspect
from .strategy_experiment import NY
from .timeutils import parse_timestamp, utc_now

ROOT = Path("research_runs/xrn-20261228")
SYMBOLS = ("XRN", "XLRE", "SPY")
ENTRY = datetime(2026, 12, 29, 9, 35, tzinfo=NY)
EXIT = datetime(2027, 1, 5, 15, 55, tzinfo=NY)


def measure(first, last):
    failed = [(side, s) for side, point in (("entry", first), ("exit", last))
              for s in SYMBOLS if not inspect(point[s], point["SPY"])[1]]
    if any("error" in p[s] for p in (first, last) for s in SYMBOLS):
        return dict(status="missing", failed=failed)
    net = {s: last[s]["bid"]/first[s]["ask"]-1 for s in SYMBOLS}
    def mid(q):
        return (q["bid"]+q["ask"])/2
    midpoint = {s: mid(last[s])/mid(first[s])-1 for s in SYMBOLS}
    excess = {s: net["XRN"]-net[s] for s in SYMBOLS[1:]}
    return dict(status="complete", failed=failed, returns=net, midpoint=midpoint,
                excess=excess, beat_both=min(excess.values()) > 0,
                passed=not failed and min(excess.values()) > 0)


def validate(data, when, now):
    observed = parse_timestamp(data["observed"])
    quotes = data["quotes"]
    if (data["when"] != when.isoformat() or data["feed"] != "sip"
            or not when + timedelta(minutes=16) <= observed <= now
            or set(quotes) != set(SYMBOLS)):
        raise ValueError("Wrong quote archive")
    for q in quotes.values():
        if q == {"error": "unavailable"}:
            continue
        if ("error" in q or not 0 < q["bid"] <= q["ask"] or not isfinite(q["ask"])
                or not when - timedelta(seconds=15) <= parse_timestamp(q["time"]) < when):
            raise ValueError("Invalid quote")
    return quotes


def render_xrn(root):
    import streamlit as st
    with st.expander("Chiron Real Estate | XRN vs SPY and XLRE"):
        st.write("A director bought 3,000 shares on December 28, increasing direct holdings "
                 "from 3,060 to 6,060. [View Form 4](https://www.sec.gov/Archives/edgar/data/1533615/000162828026081327/0001628280-26-081327-index.htm)")
        st.caption("December 29 at 9:35 a.m. to January 5 at 3:55 p.m. Eastern. "
                   "Quoted prices only. No orders, dividends or additional slippage.")
        st.caption("XRN exceeded the 15 basis point spread limit on all five prior mornings.")
        now = utc_now()
        points = []
        try:
            for label, when in (("Entry", ENTRY), ("Exit", EXIT)):
                if now < when + timedelta(minutes=16):
                    st.info(f"{label} quotes pending.")
                    return
                path = root / ROOT / when.strftime("%Y%m%d-%H%M.json")
                if not path.exists():
                    st.warning(f"{label} quote archive is overdue.")
                    return
                point = validate(load(path), when, now)
                points.append(point)
                rows = []
                for s in SYMBOLS:
                    q = point[s]
                    spread, valid = inspect(q, point["SPY"])
                    status = ("Missing" if spread is None else "Wide spread" if spread > 15
                              else "Passed" if valid else "SPY timing unavailable or out of sync")
                    rows.append({"Symbol": s, label + (" ask" if label == "Entry" else " bid"):
                                 q.get("ask" if label == "Entry" else "bid"),
                                 "Spread (bp)": None if spread is None else round(spread, 2),
                                 "Check": status})
                st.dataframe(rows, hide_index=True)
            result = measure(*points)
            if result["status"] == "missing":
                st.warning("A quote is missing. Returns withheld.")
                return
            st.dataframe([{"Symbol": s, "Ask to bid": f"{result['returns'][s]:+.2%}",
                           "Midpoint": f"{result['midpoint'][s]:+.2%}",
                           "XRN lead": f"{100*result['excess'][s]:+.2f} pp" if s != "XRN" else "-"}
                          for s in SYMBOLS], hide_index=True)
            if result["failed"]:
                st.warning("Quote checks failed. Returns are for comparison only.")
            elif result["passed"]:
                st.success("XRN beat both benchmarks and passed the quote checks.")
            else:
                st.write("XRN did not beat both benchmarks.")
        except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
            st.warning("Unable to verify the quote archive. Returns withheld.")
