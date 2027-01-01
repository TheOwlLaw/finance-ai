"""Offline view of the registered DAL comparison."""
from datetime import timedelta
import json

from .afternoon_breadth import load
from .insider_experiment import daily_prices
from .leadership_forward import stamp
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

NAME = "dal-owner-20261218"
KEY = "000119312526503585"
DOCUMENT = "10b341da1c3d9d18cb0e20e157b7c3583674479a1370c62ec50e0d3b402333a4"
PIN = "4890ac9568edefdada1434e4f8e54497e7ade38235cf4cab14f26f1dea34a6c6"
FUNDS = ["DAL", "SPY", "JETS"]


def score(days, prices, bps):
    gross = {s: prices[s][days[-1]]["c"] / prices[s][days[0]]["o"] for s in FUNDS}
    net = {s: g * (10000 - bps) / (10000 + bps) - 1 for s, g in gross.items()}
    stress = gross["DAL"] * 9950 / 10050 - 1
    return dict(returns=net, excess={s: net["DAL"] - net[s] for s in FUNDS[1:]},
                stress_excess={s: stress - net[s] for s in FUNDS[1:]})


def session_parts(days, bars, bps):
    """Attribute a fixed holding's price changes to daytime and overnight."""
    scale = (10000-bps)/(10000+bps)/bars[days[0]]["o"]
    daytime = sum(bars[d]["c"]-bars[d]["o"] for d in days)
    overnight = sum(bars[b]["o"]-bars[a]["c"] for a,b in zip(days,days[1:]))
    return daytime*scale, overnight*scale


def comparison_snapshot(root, now, registration_file, name, pin, funds, scorer):
    registration = load(root / registration_file)
    folder = root / "research_runs" / name
    local = folder / "registration.json"
    if digest(registration) != pin or (local.exists() and load(local) != registration):
        raise ValueError("Registration mismatch")
    calendar = registration["calendar"]
    dates = [day["date"] for day in calendar]
    due = [stamp(day, "close") + timedelta(minutes=16) for day in calendar]
    ready = sum(t <= now for t in due)
    results = {"ready": ready, "completed": 0, "total": len(dates),
               "next": due[ready] if ready < len(dates) else None}
    for n in range(ready, 0, -1):
        path = folder / (dates[n-1] + ".json")
        if not path.exists():
            continue
        archive = json.loads(path.read_bytes())
        raw = archive["raw"]
        checked = parse_timestamp(archive["checked"])
        if (archive["registration"] != pin or digest(raw) != archive["sha"]
                or not due[n-1] <= checked <= now):
            raise ValueError("Invalid price archive")
        prices = {s: daily_prices(raw[s]) for s in funds}
        if any(sorted(bars) != dates[:n] for bars in prices.values()):
            raise ValueError("Unexpected dates")
        results.update(scorer(dates[:n], prices, registration["plan"]["bps"]))
        results["session_parts"] = {
            s: session_parts(dates[:n], prices[s], registration["plan"]["bps"]) for s in funds}
        results.update(completed=n, through=dates[n-1], checked_at=checked,
                       delay_minutes=(checked - due[n-1]) // timedelta(minutes=1))
        break
    return results


def snapshot(root, now):
    return comparison_snapshot(root, now, "analysis/dal_owner_registration.json", NAME, PIN, FUNDS, score)


def render_comparison(root):
    import streamlit as st

    with st.expander("Delta Air Lines | DAL vs SPY and JETS"):
        st.write("Will Delta beat both the broad market and the airline ETF over five sessions?")
        st.caption("December 21–28, 2026 · Adjusted open to close · 10 bp per side · Research only")
        st.markdown("[Berkshire Hathaway filing](https://www.sec.gov/Archives/edgar/data/27904/000119312526503585/0001193125-26-503585.txt) · Indirect purchases through National Indemnity")
        st.caption("Existing holding. The November filing showed 64,450,000 shares as of September 30. "
                   "The December Form 3 showed 65,791,238 before the six reported purchases. "
                   "Those purchases added 3,815,762 shares (+5.8%), bringing the balance to 69,607,000.")
        st.markdown("[Prior ownership report](https://www.sec.gov/Archives/edgar/data/27904/0001193125-26-464189.txt) "
                    "· [Form 3 balance](https://www.sec.gov/Archives/edgar/data/27904/0001193125-26-503583.txt)")
        try:
            data = snapshot(root, utc_now())
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            st.warning("Unable to verify the registration or price history.")
            return
        n = data["completed"]
        st.progress(n / data["total"], text=f"{n} of {data['total']} sessions measured")
        if n < data["ready"]:
            st.warning("Waiting for delayed prices from completed sessions.")
        if n:
            st.caption("Measured through " + data["through"])
            for col, s in zip(st.columns(3), FUNDS):
                col.metric(s, f"{data['returns'][s]:+.2%}", border=True)
            st.dataframe([{"Benchmark": s, "DAL lead (pp)": round(100 * data["excess"][s], 3),
                           "DAL lead at 50 bp (pp)": round(100 * data["stress_excess"][s], 3)}
                          for s in FUNDS[1:]], hide_index=True)
            st.caption("Positive gaps favor Delta. The stress test raises only DAL costs to 50 bp per side.")
            if n == data["total"]:
                st.write("DAL beat both benchmarks." if min(data["excess"].values()) > 0
                         else "DAL fell short of the two-benchmark goal.")
        if data["next"]:
            st.caption(data["next"].strftime("Next scheduled measurement · %b %d at %H:%M Eastern"))
