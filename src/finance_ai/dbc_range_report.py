"""Read-only range comparison registered in analysis/dbc_range.md."""
from pathlib import Path
from datetime import timedelta
from .afternoon_breadth import load
from .strategy_experiment import normalize_bars
from .timeutils import parse_timestamp, utc_now

DATES = ["2026-12-29","2026-12-30","2026-12-31"] + [
    f"2027-01-{d:02}" for d in (4,5,6,7,8,11,12,13,14,15,19,20,21,22,25,26,27,28)]
DUE = parse_timestamp("2027-01-28T21:16:00Z")
WIDTHS = {"Fixed": 6.9631, "Recent volatility": 6.6448}
FILE = Path("research_runs/forecast-outcomes/dbc-range.json")


def score(raw):
    days, bars = normalize_bars(raw, ["DBC","SPY"], "SPY")
    if days != DATES or sorted(bars["DBC"]) != DATES:
        raise ValueError("Incomplete holding period")
    def growth(s):
        return bars[s][days[-1]]["c"]/bars[s][days[0]]["o"]
    gap = 100*(growth("DBC")-growth("SPY"))*.999/1.001
    return dict(gap=gap, scores={k:2*w+10*max(0,abs(gap)-w) for k,w in WIDTHS.items()})


def read(root, now):
    path = root/FILE
    if not path.exists():
        return None
    saved = load(path)
    if (not DUE <= parse_timestamp(saved["checked"]) <= now or saved["feed"] != "sip"
            or saved["result"] != score(saved["raw"])):
        raise ValueError("Cannot reproduce range score")
    return saved["result"]


def refresh(root):
    now = utc_now()
    if now < DUE:
        return "pending"
    if read(root, now):
        return "scored"
    from analysis.forecast_watch import publish
    from .form4_forward import clients
    from .leadership_forward import stamp
    broker, market = clients()
    calendar = broker.calendar(DATES[0], DATES[-1])
    checked = parse_timestamp(broker.clock()["timestamp"])
    if (market.feed != "sip" or checked < DUE or abs((utc_now()-checked).total_seconds()) > 30
            or [d["date"] for d in calendar] != DATES
            or stamp(calendar[-1],"close")+timedelta(minutes=16) != DUE):
        raise ValueError("Calendar, clock or feed changed")
    raw = market.daily_bars_batch(["DBC","SPY"], DATES[0], stamp(calendar[-1],"close").isoformat())
    publish(root/FILE, dict(checked=checked.isoformat(),feed=market.feed,raw=raw,result=score(raw)))
    if not read(root, utc_now()):
        raise ValueError("Missing range score")
    return "scored"


# Gross DBC minus SPY forecasts from the December 28 close.
# Apply the same round-trip factor as score() before comparing magnitudes.
CALLS = (
    ("126-session momentum", "DBC", None),
    ("Volume balance", "SPY", None),
    ("Ridge regression", "SPY", -0.7862232433164418),
    ("Historical mean", "SPY", -0.6142056382198479),
    ("Zero gap", "Tie", 0.0),
)


def forecast_rows(gap=None):
    from math import isfinite
    if gap is not None and not isfinite(gap):
        raise ValueError("Invalid return gap")
    rows = []
    for method,pick,gross in CALLS:
        predicted = None if gross is None else gross*.999/1.001
        row = {"Method":method,"Pick":pick,
               "DBC minus SPY":"Direction only" if predicted is None else f"{predicted:+.3f} pp"}
        if gap is not None:
            winner = "DBC" if gap>0 else "SPY" if gap<0 else "Tie"
            row["Direction"] = ("Reference" if pick=="Tie" else "Tie" if winner=="Tie"
                                else "Correct" if pick==winner else "Incorrect")
            row["Absolute error"] = "—" if predicted is None else f"{abs(gap-predicted):.3f} pp"
        rows.append(row)
    return rows


def ridge_review(gap=None):
    """Compare unrounded forecasts on the same cost basis as the outcome."""
    from math import isfinite
    values = {name: gross*.999/1.001 for name, _, gross in CALLS if gross is not None}
    ridge, base = values["Ridge regression"], values["Historical mean"]
    midpoint = (ridge+base)/2
    if gap is None:
        return (f"Ridge moves the historical estimate by {ridge-base:+.3f} pp. "
                f"It will be closer if DBC trails SPY by more than about {abs(midpoint):.3f} pp.")
    if not isfinite(gap):
        raise ValueError("Invalid return gap")
    delta = abs(gap-base)-abs(gap-ridge)
    if abs(delta) < .0005:
        return "Absolute errors differ by less than 0.0005 pp."
    change = "reduced" if delta > 0 else "increased"
    return f"Ridge {change} absolute error by {abs(delta):.3f} pp versus the historical mean."


def render_range(root):
    import streamlit as st
    with st.expander("DBC versus SPY | 21-session forecasts"):
        st.caption("December 29 open through January 28 close. Both ranges target 80% coverage. "
                   "They estimate the size of the return gap in percentage points, not its direction.")
        now = utc_now()
        try:
            result = read(root, now)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            st.warning("Range result could not be verified.")
            return
        st.markdown("**Which fund will finish ahead?**")
        st.table(forecast_rows(result["gap"] if result else None))
        st.caption("December 28 forecasts for the same holding period. Negative gaps favor SPY. "
                   "The zero gap is a reference for forecast error. The methods share data, "
                   "so agreement does not count as independent evidence.")
        st.caption("Only momentum determines the initial paper target. The model and mean both "
                   "favored SPY against a DBC momentum pick in 28 earlier nonoverlapping periods. "
                   "SPY won 13 and trailed by 0.183 percentage points on average.")
        st.markdown("**Did the extra market signals help?**")
        st.write(ridge_review(result["gap"] if result else None))
        st.caption("Since 2022, when ridge lowered the estimate by less than 0.25 pp before costs, "
                   "it reduced mean squared error on only 5 of 21 start schedules. "
                   "The schedules share data and had a median of nine qualifying holds each. "
                   "This measures forecast accuracy, not trading returns.")
        st.markdown("**How wide could the gap be?**")
        rows = []
        for name, width in WIDTHS.items():
            row = {"Method":name, "Lower":-width, "Upper":width}
            if result:
                row.update(Inside="Yes" if abs(result["gap"]) <= width else "No",
                           Score=round(result["scores"][name],4))
            rows.append(row)
        st.table(rows)
        st.caption("Historical context for December 29. When DBC led over 126 sessions but fell "
                   "over the last 21 while SPY rose, the volatility range covered 77 of 79 "
                   "overlapping starts in the 2017–2026 replay. Only 11 nonoverlapping holds fit. "
                   "The median range was ±9.94 pp, wider than the current ±6.64 pp. "
                   "The historical hit rate is not a probability for this forecast.")
        if result:
            st.metric("DBC minus SPY", f"{result['gap']:+.4f} pp")
            st.caption("Lower scores are better. Score equals width plus ten times the distance outside.")
        elif now < DUE:
            st.caption("Scoring opens January 28, 2027 at 4:16 p.m. Eastern.")
        else:
            st.warning("Waiting for verified prices for all 21 sessions.")
        st.markdown("**Why volume favors SPY**")
        st.caption("Through December 28, DBC had three more down days than up days over 21 sessions. "
                   "Down-day volume exceeded up-day volume by 9.05% of total volume. Both rules "
                   "favor SPY. They share the same price data and count as one prediction.")
        if result:
            st.write("SPY finished ahead." if result["gap"] < 0 else
                     "DBC finished ahead." if result["gap"] > 0 else "The funds tied.")
        st.caption("When both rules favored SPY while DBC led momentum, SPY won 2 of 9 earlier "
                   "and 5 of 10 recent nonoverlapping holds. Its mean gaps were -1.23 and -0.78 pp. "
                   "These small samples use the first eligible entry after each hold.")
        st.caption("The volume rule trailed holding SPY on all 21 recent historical schedules. "
                   "This forecast has no effect on paper orders.")
        st.caption("Research only. Uses adjusted daily prices with 0.10% per side for each fund, "
                   "independent of paper order fills.")


if __name__ == "__main__":
    from time import sleep
    while utc_now() < parse_timestamp("2027-02-04T00:00:00Z"):
        try:
            status = refresh(Path.cwd())
            print(utc_now(),status,flush=True)
            if status == "scored":
                break
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(min(3600,max(300,(DUE-utc_now()).total_seconds())))
