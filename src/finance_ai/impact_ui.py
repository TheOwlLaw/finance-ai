"""Read-only forward volatility dashboard."""
from collections import defaultdict
from math import isfinite
from statistics import mean

from .afternoon_breadth import digest, load
from .leadership_forward import stamp
from .timeutils import parse_timestamp, utc_now
from datetime import timedelta


def read_sessions(folder, now):
    sessions = {}
    rejected = []
    for path in sorted(folder.glob("????-??-??.json")):
        try:
            call = load(path)
            day = call["day"]
            at = parse_timestamp(call["registered"])
            if day["date"] != path.stem or not at < stamp(day,"open") or at > now:
                raise ValueError("Invalid registration")
            result = None
            target = folder / (path.stem+"-result.json")
            if target.exists():
                result = load(target)
                if (result["pin"] != digest(call) or len(result["outcomes"]) != len(call["rows"])
                        or now < stamp(day,"close")+timedelta(minutes=16)):
                    raise ValueError("Invalid result")
                for row in result["report"].values():
                    if row["count"] <= 0 or not all(isfinite(row[k]) and row[k]>=0
                            for k in ("median_mae_bp","comparator_mae_bp")):
                        raise ValueError("Invalid score")
            sessions[path.stem] = call, result
        except (ValueError, TypeError, AttributeError, KeyError, OSError):
            rejected.append(path.stem)
    return sessions, rejected


def summary(sessions, symbol, seconds):
    totals = defaultdict(list)
    for _, result in sessions.values():
        if result:
            for key, label in (("previous","Previous session"),("event","News range midpoint")):
                row = result["report"].get(f"{symbol}/{seconds}/{key}")
                if row:
                    totals[label].append(row)
    return [{"Comparison": label, "Sessions": len(rows), "Windows": sum(r["count"] for r in rows),
             "Median error (bp)": round(mean(r["median_mae_bp"] for r in rows),2),
             "Comparison error (bp)": round(mean(r["comparator_mae_bp"] for r in rows),2)}
            for label, rows in totals.items()]


def render(root):
    import streamlit as st
    from analysis.impact_forward import FUNDS, ROOT
    now = utc_now()
    sessions, rejected = read_sessions(root/ROOT, now)
    st.title("Move forecasts")
    st.caption("Research only · Expected size of price changes in either direction. These forecasts do not place orders.")
    if rejected:
        st.warning("Excluded unverified sessions — "+", ".join(rejected))
    if not sessions:
        st.info("Waiting for a premarket forecast.")
        return
    a,b,c = st.columns(3)
    day = a.selectbox("Session",sorted(sessions,reverse=True))
    symbol = b.selectbox("Fund",FUNDS)
    hours = c.radio("Hours ahead",[1,4],horizontal=True)
    call,result = sessions[day]
    chart = []
    for i,(s,h,k,p,last,n) in enumerate(call["rows"]):
        if (s,h) != (symbol,hours*3600):
            continue
        start = stamp(call["day"],"open")+timedelta(minutes=k)
        row = {"Start (ET)":start.strftime("%H:%M"), "10-session median":p*100,
               "Previous session":None if last is None else last*100}
        if result:
            actual = result["outcomes"][i]
            row["Observed"] = None if actual is None else actual*100
        chart.append(row)
    due = stamp(call["day"],"close")+timedelta(minutes=16)
    state = "Scored" if result else ("Awaiting data" if now>=due else "Pending")
    a,b,c = st.columns(3)
    a.metric("Forecast windows",len(chart))
    b.metric("Session status",state)
    c.metric("Scored sessions",sum(r is not None for _,r in sessions.values()))
    st.subheader(f"{symbol} · Absolute move (%)")
    st.caption(f"Saved at {call['registered'][11:19]} UTC · Scoring starts at {due:%H:%M} ET. Each point uses the start time on the horizontal axis.")
    if chart:
        st.line_chart(chart,x="Start (ET)",y=list(chart[0])[1:],height=285)
    else:
        st.info("No forecasts for this selection.")
    st.subheader("Accuracy across all sessions")
    rows = summary(sessions,symbol,hours*3600)
    if rows:
        st.dataframe(rows,hide_index=True,width="stretch")
    else:
        st.info("No matched outcomes yet for this fund and horizon.")
    st.caption("Lower mean absolute error is better. 100 basis points equal one percentage point. Each session has equal weight because windows overlap. News comparisons use only minutes with matching estimates.")
