"""Local-only paper trading overview."""
from datetime import timedelta
import os
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

from .entry_report import awaiting_entry, order_note, readiness
from .momentum_context import load_context
from .forecast_outcomes import FORECASTS, breakdown
from .timeutils import parse_timestamp, utc_now
from .headline_study import scorecard
from .operator_pause import change, token, PAUSE
from .storage import Database
from .trial_ledger import read_trial_snapshot, request_trial_stop
from .trial_monitor import runtime_snapshot
from .trial_ui import LOCAL, local_time, window_text

TRIAL = "momentum-forward-paper-v1"


def matched_history(root):
    import json
    from .strategy_experiment import digest
    try:
        data = json.loads((Path(root)/"analysis/selector_matched.json").read_bytes())
        plan = json.loads((Path(root)/"config/paper_trial_v1.json").read_bytes())
        if digest(data)!="9dc4aefb10842a33c372da83f26c61d3cd0a9748c2455ba463dc68956a9314e9" or digest(plan)!=data["plan"]:
            raise ValueError("Replay mismatch")
    except (OSError, ValueError, TypeError):
        st.caption("Matched historical comparison unavailable for this plan.")
        return
    st.caption("Momentum is the paper strategy. The selector is a research model that votes among momentum, SPY and QQQ. These simulations use identical dates and charge 0.10% per fill.")
    for h in data["histories"]:
        st.write(f'{h["start"]} to {h["end"]} · {h["pairs"]["Momentum vs SPY"]["windows"]:,} overlapping 63-session trials')
        st.dataframe([{"Comparison":name, "Ahead %":r["win_rate"], "Tied %":r["ties"],
                       "Median gap (pp)":r["median_pp"], "Worst gap (pp)":r["worst_pp"],
                       "Win % by start":f'{r["low"]:.1f}–{r["high"]:.1f}'}
                      for name,r in h["pairs"].items()], hide_index=True)
    st.caption("The range shows how win rates vary across 63 starting dates using disjoint trials within each schedule. Schedules share dates. Historical results exclude intraday stops and rejected orders.")


    try:
        stress = json.loads((Path(root)/"analysis/selector_sensitivity.json").read_bytes())
        if digest(stress)!="d7b503d87e1c85bbc740d3d8c49c52ae3810a22a655a1bbe783672f070934322" or stress["plan"]!=data["plan"]:
            raise ValueError("Unverified history")
    except (OSError, ValueError, TypeError):
        st.caption("Historical quote sensitivity unavailable.")
        return
    st.write("How much did the strongest trial matter?")
    reference = st.radio("Compare the selector with", ["SPY","QQQ"], horizontal=True,
                         key="historical_selector_reference")
    summary = stress["stats"][reference]
    best = summary["best1"]
    st.caption(f'Across 33 disjoint trials the selector averaged {summary["mean"]:+.2f} pp vs {reference}. '
               f'Excluding {best["start"]} through {best["end"]} leaves {best["remaining"]:+.2f} pp.')
    chart = pd.DataFrame(stress["rows"]).rename(columns={"end":"Trial end",reference:"Gap (pp)"})
    st.bar_chart(chart,x="Trial end",y="Gap (pp)",height=230)
    st.dataframe([{"Excluded":label,"From":summary[k]["start"],"Through":summary[k]["end"],
                   "Remaining mean (pp)":round(summary[k]["remaining"],3)}
                  for k,label in (("best1","Best trial"),("worst1","Worst trial"),
                                  ("best4","Best four consecutive"),("worst4","Worst four consecutive"))],
                 hide_index=True)
    st.caption("One schedule ending Dec 28, 2026. Simulated buys at the ask and sales at the bid, plus 0.10% per fill. Each row removes a different period chosen after seeing results. These are historical stress tests.")


def curve(snapshot):
    if snapshot["report"]["comparison_status"] != "measured":
        return pd.DataFrame()
    frame = pd.DataFrame(snapshot["comparison_marks"])
    budget = snapshot["plan"]["initial_cash_each_leg"]
    return pd.DataFrame({
        "Time": pd.to_datetime(frame.observed_at, utc=True).dt.tz_convert(LOCAL),
        "Strategy": (frame.strategy_equity / budget - 1)*100,
        "SPY": (frame.control_equity / budget - 1)*100,
    })


@st.cache_data(ttl=300, show_spinner=False)
def studies(root, path):
    # Include paired sector and peer comparisons.
    return scorecard(root, str(path))


@st.cache_data(ttl=300, show_spinner=False)
def timing_rows(root, now_day):
    from .news_coverage import registered_timing
    return registered_timing(root)


@st.cache_data(ttl=300, show_spinner=False)
def coverage_rows(root, now_day):
    from datetime import timedelta
    from analysis.late_target_study import schedule, session
    from analysis.late_targets import CUTOFF
    from .news_coverage import audit, study_label

    now = utc_now()
    days = [(day, cutoff) for day, cutoff in schedule(root) if cutoff <= now]
    polls = audit(root, [CUTOFF] + [cutoff for _, cutoff in days])
    from analysis.late_targets import archived_receipts
    try:
        receipts = archived_receipts(polls)
    except (OSError, sqlite3.Error, ValueError, TypeError):
        receipts = {}
    results = {CUTOFF: "Initial example"}
    for day, cutoff in days:
        try:
            status, _ = session(root/"research_runs/late-targets-v1", day, cutoff, now)
            results[cutoff] = study_label(status, polls[cutoff])
        except (OSError, TypeError, ValueError, KeyError, IndexError):
            results[cutoff] = "Check archive"
    return [{"News day (UTC)": (cutoff-timedelta(days=1)).date().isoformat(),
             "Study": results[cutoff], **receipts.get(cutoff, {}), "Verified polls": item["polls"],
             "Limited polls": item["limited"], "Longest gap (min)": item["longest_minutes"],
             "Coverage": "No polls verified" if not item["polls"] else
                         "Regular" if item["continuous"] else "Gaps or limits"}
            for cutoff,item in sorted(polls.items(), reverse=True)]


def news_exclusions(row):
    reasons = {"skew":"more than 5 seconds from SPY", "spread":"spread over 15 basis points",
               "unavailable":"missing or invalid quote", "benchmark":"SPY quote failed checks"}
    checks = row.get("checks")
    if checks is None:
        checks = {s:(row["stage"],why) for s,why in row["reasons"].items()}
    return "Unscored · " + ", ".join(f"{s} {stage} ({reasons[why]})"
                                      for s,(stage,why) in checks.items())


def delayed_news_panel(root):
    from analysis.delayed_news import assessment, ROOT, MIN

    if not (root/ROOT/"call.json").exists():
        return
    with st.expander("News forecast · NVDA vs SPY · 30 minutes"):
        try:
            call, row = assessment(root)
            due = parse_timestamp(call["end"]) + 16*MIN
            st.write(f"**Prediction · {call['pick']} ahead** · Recorded {local_time(call['checked'])}")
            st.caption(f"NVDA minus SPY over the first five full minutes after receipt was {call['initial_pp']:+.3f} pp. "
                       f"Research only. Window from {local_time(call['entry'])} to {local_time(call['end'])}.")
            if row["status"] == "pending":
                st.caption("Score after " + local_time(due.isoformat()))
            elif row["status"] == "measured":
                verdict = {True:"Correct", False:"Missed", None:"Tie"}[row["direction_correct"]]
                st.write(f"{verdict} at midpoints · NVDA minus SPY {row['price_gap_pp']:+.3f} pp")
                st.caption(f"Bid-ask range {row['low']:+.3f} to {row['high']:+.3f} pp. "
                           f"NVDA after crossing the spread and paying 0.10% per fill vs SPY midpoints {row['stock_net_pp']:+.3f} pp. "
                           "Choosing SPY matches the benchmark by definition.")
                if row["low"] <= 0 <= row["high"]:
                    st.caption("The quote range includes zero, so the direction is uncertain.")
            else:
                st.caption(news_exclusions(row) if row["status"]=="unpaired" else "Awaiting archived quotes.")
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
            st.warning("Unable to verify the news forecast.")
        if (root/ROOT/"peers.json").exists():
            try:
                from analysis.delayed_news_peers import report
                peer = report(root)
                st.write("**Separate prediction · NVDA trails five chip stocks**")
                st.caption(f"Initial NVDA gap {peer['initial']:+.3f} pp vs equal weights of AMD, AVGO, INTC, MU and QCOM. Same 30-minute window. Both comparisons use the same NVDA move.")
                if peer["status"] == "measured":
                    st.caption(f"NVDA minus peers at midpoints {peer['gap']:+.3f} pp · After spreads and fees on both sides {peer['after_costs']:+.3f} pp.")
                elif peer["status"] == "unpaired":
                    st.caption(news_exclusions(peer))
                elif peer["status"] != "pending":
                    st.caption("Waiting for complete verified quotes for all five peers, NVDA and SPY.")
            except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
                st.warning("Unable to verify the peer comparison.")
        if (root/ROOT/"same-clock").exists():
            try:
                from analysis.delayed_news_baseline import archived
                history = archived(root)
                st.write("**How often did early weakness persist?**")
                rows = []
                for name, groups in history.items():
                    lag = groups[-1]
                    rows.append({"Against": name, "Scored days": sum(g["n"] for g in groups.values()),
                                 "Early lags": lag["n"], "Lagged again": lag["correct"],
                                 "Later mean gap (pp)": round(lag["avg"],3),
                                 "Later median gap (pp)": round(lag["median"],3)})
                st.dataframe(rows, hide_index=True, width="stretch")
                st.caption("Prior 20 sessions at the same times, regardless of news. Later gaps are NVDA minus the comparison at midpoints after an early lag. Missing quote pairs are excluded. Peers require all five stocks.")
            except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
                st.caption("Prior-session comparison unavailable.")


def news_selection_panel(forecasts):
    from analysis.news_selection import attribution
    result = attribution(forecasts)
    if not result:
        return
    st.caption(f"Stock picks on {result['stocks']} of {result['measured']} measured calls. "
               f"Choosing SPY for every call gives a zero gap.")
    from analysis.news_selection import stronger_leads
    trial = stronger_leads(forecasts)
    st.write(f"**Stronger leads vs SPY** {trial['score']:+.4f} pp per scored day "
             f"({trial['delta']:+.4f} pp vs original)")
    st.caption(f"Keeping only displayed leads above 0.20 pp retains {trial['kept']} of "
               f"{result['stocks']} measured stock picks. Other calls hold SPY. Research only.")
    if trial["mixed"]:
        st.caption(f"Compared with randomly keeping the same number of original picks each day, "
                   f"the filter adds {trial['selection']:+.4f} pp per scored day. "
                   f"Only {trial['mixed']} days have both retained and dropped picks. Timing may differ.")
    else:
        st.caption("No day has both retained and dropped stock picks yet. The effect of choosing stronger leads is unresolved.")
    if result["selection"] is None:
        st.caption("No simultaneous group has both stock and SPY picks yet. Stock selection cannot be separated from how often the model chose SPY.")
        return
    st.write(f"**Stock selection contribution · {result['selection']:+.4f} pp per scored day**")
    st.caption(f"Randomly choosing the same number of stocks in each start window would average {result['baseline']:+.4f} pp vs SPY using the observed returns. "
               f"The forecast beat that average in {result['positive']} of {result['mixed']} windows with both kinds of picks. Other windows contribute zero to selection.")


def forecast_table(root):
    st.subheader("Upcoming and scored forecasts")
    st.caption("Research only · The table uses the December 24, 2026 open. Adjusted daily prices may differ from paper fills.")
    rows = []
    now = utc_now()
    components = {}
    for key, (label, due, _, _) in FORECASTS.items():
        status = "Pending" if now < parse_timestamp(due) else "Awaiting verified prices"
        values = {}
        try:
            result = breakdown(root, key, now)
            if result is not None:
                status = "Correct" if result["hit"] else "Missed"
                values = result
        except (OSError, ValueError, TypeError, KeyError, IndexError, ImportError, ArithmeticError):
            status = "Check archive"
        def points(field):
            return f"{values[field]:+.3f} pp" if values else "—"
        rows.append({"Prediction": label, "Score after": local_time(due), "Status": status,
                     "Price gap": points("gross"), "Adjustment": points("adjustment"), "Net gap": points("net")})
        if key == "targets":
            components = values.get("components", {})
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption("Adjustment shows the effect on the gap. FXI has a fixed hurdle. The analyst basket pays 0.10% per side on stocks only. SPY and DBC both pay 0.10% per side in their comparison.")
    if components:
        with st.expander("Analyst basket · each stock against SPY"):
            st.dataframe([{"Stock": symbol, "Before costs": f"{c['gross']:+.3f} pp",
                           "After costs": f"{c['net']:+.3f} pp"} for symbol,c in components.items()],
                         hide_index=True)
            st.caption("Each stock has equal initial weight. These are components of one forecast.")

    delayed_news_panel(root)
    with st.expander("Adaptive forecast · QQQ vs SPY · 21 sessions"):
        try:
            from analysis.relative_call import snapshot as adaptive_snapshot
            call = adaptive_snapshot(root, now)
            st.caption("Dec 29, 2026 open through Jan 28, 2027 close. Both funds pay 0.10% per side. Research only.")
            for i, name in enumerate(("Trend model", "Pooled model")):
                text = f"{name} estimates a {call['probabilities'][i]:.1%} chance of QQQ beating SPY."
                if call["status"] == "scored":
                    text += f" Brier loss {call['losses'][i]:.3f}."
                st.write(text)
            st.caption("Historical reference · 57.8% from 2007–2016. Across 21 overlapping schedules in the later replay, the trend model improved on this fixed probability in 3 schedules and the pooled model in 0, measured by Brier loss. Lower loss is better.")
            if call["status"] == "scored":
                st.metric("QQQ minus SPY", f"{call['gap']:+.3f} pp")
            else:
                st.caption(call["status"].capitalize())
            st.caption("Both models selected QQQ on all 2,359 overlapping entry dates tested from July 2017 to November 2026. Holding QQQ matched every selection. The models showed no advantage from switching funds.")
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            st.warning("Unable to verify the adaptive forecast.")
    with st.expander("December 29 premarket | QQQ and DBC relative to SPY"):
        from analysis.dec29_premarket import report as premarket_report
        st.caption("Changes from Dec 28 just before close. The range uses both sides of each spread. Quotes must be within 15 seconds of the target and five seconds of SPY. Unadjusted prices only. No orders.")
        try:
            observations = premarket_report(root,now)
            if observations:
                st.dataframe(observations,hide_index=True)
            st.caption(f"{len(observations)//2} of 3 snapshots saved. Targets at 07:35, 08:30 and 09:09 Eastern, delayed at least 16 minutes.")
        except (OSError,KeyError,ValueError,TypeError,ArithmeticError):
            st.warning("Unable to verify premarket quotes.")
    with st.expander("Historical comparison | Momentum and selector vs SPY"):
        matched_history(root)
    with st.expander("Daily quote simulation | QQQ, DBC and SPY"):
        daily_selector_panel(root,now)
    with st.expander("Three forward tests | 21 daily votes"):
        st.caption("Research simulation only. The selector does not place paper orders.")
        try:
            from analysis.selector_forward import progress as check_selector
            selections,books = check_selector(root,now)
            st.dataframe([{"First session":r["start"],"Last session":r["end"],"Status":r["status"],
                           "Pick":r.get("target") or ("Cash" if "target" in r else ""),
                           "vs SPY (pp)":r.get("vs_spy"),"vs QQQ (pp)":r.get("vs_qqq"),
                           "vs momentum (pp)":r.get("vs_momentum")} for r in selections],hide_index=True)
            for selection in selections:
                if "counts" in selection:
                    counts = selection["counts"]
                    if sum(counts.values())!=21 or selection["rule"] not in counts:
                        raise ValueError("Invalid vote totals")
                    support = "majority" if counts[selection["rule"]]>10 else "split vote"
                    detail = " / ".join(f"{name} {counts.get(name,0)}" for name in ("SPY","QQQ","Momentum"))
                    st.caption(f"{selection['start']} | {detail} | {selection['rule']} selected ({support}).")
            st.caption("Votes use overlapping trailing years. Counts measure how stable the choice was across dates. They do not estimate a probability of beating SPY.")
            st.caption("Separate 21-session simulations with 0.10% per fill. Each choice is recorded before the opening bell. The first QQQ period overlaps the rolling selection below. No orders.")
            from analysis.selector_delay import report as delay_report
            timing_status,choices,scores = delay_report(root,now)
            st.write("**January 29 to March 31 | Decision timing**",timing_status)
            st.caption("The delayed portfolio starts with the December 29 QQQ rule. At each rebalance it uses the previous rule choice and the current momentum leader. The current selector must beat both the delayed portfolio and SPY at both costs. Identical holdings give no timing evidence.")
            if choices:
                st.dataframe(choices,hide_index=True,width="stretch")
            if scores:
                st.caption("Compounded return (%) through the latest scored block. Costs are basis points per fill. QQQ is an additional comparator.")
                st.dataframe(pd.DataFrame(scores).round(4),hide_index=True,width="stretch")
            try:
                from analysis.selector_delay_history import table as timing_history
                st.caption("Historical 42-session comparisons starting with the same QQQ rule as this test")
                st.dataframe(timing_history(root),hide_index=True,width="stretch")
                st.caption("Only different holdings can pass. Median differences use those windows at 0.10% per fill. Passing requires beating SPY and the delayed rule at both 0.10% and 0.30%. Windows overlap and are not independent trials.")
            except (OSError,ValueError,KeyError,TypeError):
                st.caption("Historical timing summary unavailable.")
            completed = next((i for i,r in enumerate(selections) if r["status"]!="scored"),3)
            st.write(f"Continuous simulation · {21*completed} of 63 sessions scored")
            if books:
                st.dataframe([{"Portfolio":key,"End value on $100":round(100*(1+b["net"]),2),
                               "Gap vs SPY (pp)":round(100*(b["net"]-books["SPY"]["net"]),3),
                               "Drawdown (%)":round(100*b["drawdown"],2),"Fills":b["trades"]}
                              for key,b in books.items()],hide_index=True)
            st.caption("Carries positions overnight and trades only on changes. Each update uses one adjusted price history through the last consecutive scored period, including a modeled sale at its end. A missed selection breaks the series.")
        except (OSError,ValueError,KeyError,TypeError,ArithmeticError,IndexError):
            st.warning("Unable to verify the three forward tests.")
    with st.expander("Rolling strategy selection | QQQ vs SPY and DBC"):
        try:
            from analysis.relative_call import panel_snapshot
            from analysis.selector_call import comparison
            selector_panel = panel_snapshot(root,now,progress=True)
            choice = comparison(selector_panel,now)
            st.write(f"Selected {choice['target']} for Dec 29 open through Jan 28 close. Momentum selected {choice['momentum']}.")
            st.caption("Trailing 252 sessions through Dec 28, after modeled costs. " +
                       " / ".join(f"{k} {v:+.2%}" for k,v in choice["scores"].items()))
            if "curve" in selector_panel:
                curve = selector_panel["curve"]
                last = curve[-1]
                st.progress(len(curve)/21,text=f"{len(curve)} of 21 sessions through {last['Session']}")
                st.line_chart(pd.DataFrame(curve).set_index("Session"),y_label="Return (%)")
                if choice["status"]=="interim":
                    st.caption(f"Interim QQQ gap vs SPY {last['QQQ']-last['SPY']:+.3f} pp, vs DBC {last['QQQ']-last['DBC']:+.3f} pp. Final score pending.")
            if choice["status"]=="scored":
                left,right = st.columns(2)
                left.metric("QQQ vs SPY",f"{choice['vs_spy']:+.3f} pp")
                right.metric("QQQ vs DBC",f"{choice['vs_momentum']:+.3f} pp")
            elif choice["status"]!="interim":
                st.caption(choice["status"].capitalize())
            st.caption("Research only. Uses adjusted opening and closing prices with 0.10% per fill. The QQQ result overlaps the adaptive forecast and counts once. Actual paper fills can differ.")
        except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
            st.warning("Unable to verify the rolling selector comparison.")
    with st.expander("All seven fund forecasts against SPY"):
        try:
            from analysis.relative_call import panel_snapshot
            panel = panel_snapshot(root, now)
            st.caption("Dec 29 open to Jan 28 close · Estimated chance of beating SPY. A tie counts as a miss for the fund. Both sides pay 0.10% per trade.")
            st.dataframe([{"Fund": s, "Trend": f"{p[0]:.1%}", "Pooled": f"{p[1]:.1%}",
                           "Gap vs SPY": f"{panel['gaps'][s]:+.3f} pp" if "gaps" in panel else "Pending"}
                          for s,p in panel["forecasts"].items()], hide_index=True)
            if "losses" in panel:
                a,b = panel["losses"]
                st.write(f"Mean Brier loss · Trend {a:.4f} · Pooled {b:.4f} · Constant 50% forecast 0.2500")
                st.caption("Lower is better. Prices from the cross-market archive for "+panel["source_day"])
            else:
                st.caption(panel["status"].capitalize())
            st.caption("These forecasts share one market window. The separate QQQ study uses its own price archive.")
        except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
            st.warning("Unable to verify all seven forecasts and matching prices.")
    with st.expander("SPY, QQQ and gold vs SPY · 63 sessions"):
        st.caption("Dec 28, 2026 to Mar 30, 2027 · Equal initial dollars in SPY, QQQ and GLD. Adjusted prices with 0.10% per side. Research only.")
        try:
            from analysis.trio_forward import snapshot
            trio = snapshot(root, now)
            if "sessions" in trio:
                st.progress(trio["sessions"]/63, text=f"{trio['sessions']} of 63 sessions through {trio['through']}")
                for col, label, key, unit in zip(st.columns(3), ("Portfolio","SPY","Gap"), ("basket_pct","spy_pct","gap_pp"), ("%","%"," pp")):
                    col.metric(label, f"{trio[key]:+.2f}{unit}")
                st.caption("Contribution to the gap against SPY · " + " · ".join(
                    f"{symbol} {gap:+.3f} pp" for symbol,gap in trio["contributions_pp"].items()))
                if trio["status"] == "stale":
                    st.warning("Waiting for newer prices.")
                if trio["beat"] is not None:
                    st.write("Beat SPY" if trio["beat"] else "Did not beat SPY")
            else:
                st.caption("Awaiting first verified close.")
        except (ValueError, KeyError, TypeError, OSError):
            st.warning("Three-fund records could not be verified.")

    with st.expander("Late analyst revisions · 21-session follow-up"):
        st.caption("Dec 28, 2026 through Jan 27, 2027. The initial Dec 24 basket is excluded. Each qualifying day counts once against SPY after modeled stock costs.")
        try:
            from analysis.late_target_study import report
            study = report(root)
            counts = study["counts"].copy()
            coverage = coverage_rows(root, utc_now().date())
            incomplete = sum(row["Study"] == "Coverage incomplete" for row in coverage)
            if incomplete > counts.get("no_match", 0):
                coverage_rows.clear()
                raise ValueError("Coverage snapshot changed")
            counts["no_match"] = counts.get("no_match", 0) - incomplete
            counts["incomplete"] = incomplete
            st.write(" · ".join(f"{label} {counts.get(key,0)}" for key,label in (
                ("scored","Scored"),("no_match","No match"),("incomplete","Coverage incomplete"),("missed","Missed"),
                ("pending","Registered"),("future","Upcoming"),("ready","Awaiting registration"),
                ("due","Awaiting prices"))))
            if any(k.startswith("error_") for k in counts):
                st.warning("Some study records require verification.")
            if study["mean_pp"] is not None:
                st.metric("Mean daily gap vs SPY", f"{study['mean_pp']:+.2f} pp")
                st.caption(f"Days ahead of SPY · {study['wins']} of {counts['scored']}")
            from analysis.late_target_sector import report as sector_report
            from analysis.forecast_watch import publish
            st.write("**Stock selection vs sector moves**")
            st.caption("The local forecast service checks automatically every five minutes while running. Use the button for an immediate retry.")
            fetch = st.button("Update sector prices", help="Fetch only missing benchmarks for scored baskets.")
            rows = sector_report(root, publish if fetch else None)
            if rows:
                st.dataframe(rows, hide_index=True, width="stretch")
                gaps = [r["stock_minus_sector_pp"] for r in rows
                        if r["sample"] == "follow-up" and r["status"] == "scored"]
                if gaps:
                    st.metric("Mean follow-up gap vs sectors", f"{sum(gaps)/len(gaps):+.2f} pp")
                    st.caption(f"{len(gaps)} complete days. The initial basket is excluded from this average.")
            else:
                st.caption("Waiting for the first scored basket.")
            st.caption("Each stock carries equal weight. The gap vs SPY equals the stock gap vs sectors plus the sector gap vs SPY, in percentage points.")
            from analysis.late_target_timing import render as render_timing
            render_timing(root)
            st.write("**News collection coverage**")
            if coverage and "By cutoff" in coverage[0]:
                st.caption("First archived stories per UTC publication day. Timing eligible means received over six hours after publication and by midnight UTC, before filtering by issuer or headline. Late arrivals never change registered forecasts.")
            else:
                st.caption("Article receipt counts unavailable.")
            st.dataframe(coverage, hide_index=True, width="stretch")
            st.caption("06:00–24:00 UTC covers possible arrivals over six hours late. Empty baskets with gaps are counted as incomplete. Regular means verified poll gaps below ten minutes and no recorded page limits. Missing logs and downtime can hide news. Long gaps can also make timely reports appear late.")
            st.write("**When selected headlines arrived**")
            try:
                st.dataframe(timing_rows(root, utc_now().date()), hide_index=True, width="stretch")
                st.caption("Yes means the first verified feed check after publication already contained the story. A long delay can reflect missed checks. These records cannot establish when the provider first made a story available.")
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                st.caption("Headline timing unavailable.")
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            st.warning("Follow-up study unavailable.")


def predictions(root, path):
    st.subheader("Prediction review")
    st.caption("One-session stock returns after modeled costs vs SPY. Each complete trading day has equal weight. Groups can overlap.")
    try:
        rows = studies(root, path)
    except (OSError, ValueError, KeyError, sqlite3.Error):
        st.warning("Prediction history unavailable.")
        return
    if not rows:
        st.info("Waiting for recorded predictions.")
        return
    data = pd.DataFrame([{
        "Signal": r["cohort"], "Scored": r["scored"], "Beat SPY": r["wins"],
        "Unscored": r["calls"] - r["scored"], "Awaiting retry": r["retries"], "Complete days": r["complete_days"],
        "Days ahead": r["winning_days"],
        "Avg gap (pp)": 100*r["complete_excess"] if r["complete_days"] else None,
        "Excl. best (pp)": 100*r["without_best_day"] if r["without_best_day"] is not None else None
    } for r in rows])
    st.dataframe(data, hide_index=True, width="stretch", height="auto",
                 column_config={name: st.column_config.NumberColumn(format="%+.2f")
                                for name in ("Avg gap (pp)", "Excl. best (pp)")})
    st.caption("Excl. best removes one strongest complete day and averages the rest. A sign change means a single day can reverse the result.")
    st.caption("Unscored includes pending prices and retries. Small samples can change quickly. Research results do not change the fixed trial.")

    with st.expander("How much came from the sector?"):
        st.caption("Only days with prices for every stock, SPY and each corresponding sector fund. Each day has equal weight. All gaps are percentage points.")
        def pp(value):
            return "—" if value is None else f"{100*value:+.2f}"
        matched = [{"Signal": r["cohort"], "Days": r["paired_days"],
                    "vs SPY": pp(r["paired_spy"]), "vs sector": pp(r["paired_sector"]),
                    "Sector excl. best": pp(r["sector_without_best"]),
                    "Overlaps": r["overlaps"], "Peer days": r["peer_days"],
                    "vs peers": pp(r["peer_gap"])} for r in rows if r["paired_days"]]
        if matched:
            st.dataframe(matched, hide_index=True, width="stretch")
            st.caption("Overlaps count stock and session matches with the comparison group. Peer returns exclude stocks covered by the same signal policy that day and require complete remaining comparison prices. Peers may belong to other sectors.")
        else:
            st.caption("Waiting for complete sector prices.")


def daily_selector_panel(root,now):
    from analysis.selector_daily import report
    st.caption("Dec 29 through Jan 28. The selector chose QQQ and momentum chose DBC. This simulation runs independently of paper fills.")
    try:
        status,rows = report(Path(root),now)
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError,IndexError):
        st.warning("Unable to verify the daily quote simulation.")
        return
    st.write(status)
    if rows:
        st.dataframe(rows[::-1],hide_index=True)
    st.caption("Buy at the first qualifying ask from 9:35 through 9:44 Eastern. Each row estimates selling at the bid five seconds before close. Price returns include 0.10% costs each way. Quotes are delayed at least 16 minutes.")
    st.caption("Cash comparisons add ordinary dividends from ex-dates after entry without reinvestment. They are provisional and do not affect paper balances. If a split or ambiguous payment needs review, price returns may be misleading and cash comparisons are withheld.")
    st.write("Premarket test for the first 21 sessions")
    st.caption("Use SPY only if QQQ trails it across both sides of the spread at 9:09 Eastern on Dec 29. Otherwise keep QQQ. A missing quote leaves the test unscored. This affects research only.")
    try:
        from analysis.selector_premarket_call import comparison
        pick,results = comparison(Path(root),now,rows)
        st.write(f"Simulated choice · {pick}")
        if results:
            st.dataframe(results[::-1],hide_index=True)
        st.caption("Price returns after costs. The premarket pattern reversed on separate dates. When the selector chose QQQ and it trailed before the open, QQQ beat SPY in 1 of 7 initial trials and 7 of 11 additional trials. The signal is unreliable.")
    except (ValueError,KeyError,TypeError,OSError,ArithmeticError,IndexError):
        st.warning("Premarket evidence could not be verified.")


def show_selection(root, snap, runtime, step):
    report = snap["report"]
    opening = step.get("next_open")
    if report["status"] != "armed" or report.get("first_session"):
        signal = snap["signal"] or {}
        st.metric("Last saved target", signal.get("target") or ("Cash" if signal else "Pending"))
        st.caption("Signal session · " + signal.get("signal_session", "Unknown"))
        return
    preview = note = None
    if opening and runtime["status"] == "running" and step.get("status") == "waiting_market_open":
        try:
            note, preview = readiness(root, opening, utc_now(), snap["plan"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
            note = ("warning", "Unable to verify the upcoming entry check.")
    if not preview:
        st.metric("Next entry candidate", "Pending")
        if note:
            (st.warning if note[0] == "warning" else st.caption)(note[1])
        return
    st.metric("Preliminary target", preview["target"] or "Cash")
    day = preview["signal_session"]
    st.caption("Signal session · " + day)
    st.caption(note[1])
    shadow = runtime["cycle"].get("cross_market") or {}
    if shadow.get("status") != "recorded" or shadow.get("day") != day:
        return
    try:
        context = load_context(root, day, shadow["sha"])
        if context["original"] != preview["target"] or shadow["original"] != preview["target"]:
            raise ValueError("Preview mismatch")
        symbols = snap["plan"]["strategy"]["symbols"]
        rows = context["rows"]
        ranking = sorted(symbols, key=lambda s: (-rows[s]["full"], s))
        table = [{"Asset": s, "126 days": f"{rows[s]['full']:+.2%}",
                  "21 days": f"{rows[s]['month']:+.2%}"} for s in ranking]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        st.warning("The independent ranking could not confirm this preview.")
        return
    with st.expander("Why this selection?"):
        st.caption("The trial selects the strongest positive 126-session return. The 21-session column shows recent momentum for context.")
        st.dataframe(table, hide_index=True, width="stretch")


def gap_panel(snapshot, root=None):
    from .trial_ledger import execution_costs, gap_attribution

    report = snapshot["report"]
    if report["comparison_status"] != "measured":
        return
    with st.expander("What drove the difference vs SPY?"):
        entry = report["entry_comparison"]
        if entry and entry["later_gap"] is not None:
            st.caption(f"First shared valuation {100*entry['initial_gap']:+.4f} pp · "
                       f"Change since then {100*entry['later_gap']:+.4f} pp")
        costs = execution_costs(snapshot["orders"], report["books"])
        parts = gap_attribution(report["excess_return"], snapshot["plan"]["initial_cash_each_leg"], costs)
        if parts is None:
            st.caption("A pre-order quote is missing. The fill effect cannot be estimated.")
            return
        rows = [("At pre-order midpoints", parts["midpoint"]),
                ("Paper fills vs midpoints", parts["execution"]),
                ("Modeled cost difference", parts["charges"]),
                ("Total vs SPY", report["excess_return"])]
        st.dataframe([{"Since entry": name, "Percentage points": f"{round(100*v, 4) or 0.:+.4f}"}
                      for name, v in rows], hide_index=True, width="stretch")
        st.caption("Positive values favor the strategy. This estimate keeps filled quantities fixed. "
                   "Each midpoint comes from its own pre-order quote. Feed differences and price changes before fills "
                   "can affect the estimate, and midpoint fills may have been unavailable.")
        if root is not None:
            if (root/"research_runs/dbc-entry-delay").exists():
                try:
                    from analysis.dbc_entry_delay import report as entry_timing
                    timings = entry_timing(root)
                    st.write("**December 29 | Would a later DBC entry have helped?**")
                    st.dataframe(pd.DataFrame(timings).round(4),hide_index=True,width="stretch")
                    st.caption("Historical quote replay from 8:35 AM to 1 PM Central. Both funds buy at the ask and sell at the bid with 0.10% costs per side. Waiting effect compares delayed SPY with SPY bought at 8:35. Add it to the same-entry gap to compare DBC with the original SPY start. These hypothetical entries were selected after the fact and exclude actual fills.")
                except (ValueError,KeyError,TypeError,OSError):
                    st.caption("Unable to verify the December 29 timing replay.")
            try:
                from analysis.first_session_marks import review
                rows = review(root, snapshot, utc_now())
                measured = [row for row in rows if "Mid" in row]
                if measured:
                    st.write("**First 20 minutes after the first shared valuation**")
                    st.caption(f"Delayed consolidated quotes cover {len(measured)} of {len(rows)} eligible observations. "
                               "All gaps are percentage points. Low pairs the strategy bid with the SPY ask. "
                               "High uses the opposite sides. Overlaps means the range includes zero. "
                               "These observations follow the same two purchases.")
                    st.dataframe(pd.DataFrame(rows).round(4), hide_index=True, width="stretch")
            except (OSError, ValueError, KeyError, TypeError):
                st.caption("Opening quote comparison unavailable.")


def stop_panel(root, snap):
    from .afternoon_breadth import load
    from .stop_monitor import monitoring
    if not snap["report"].get("first_session"):
        return
    try:
        sessions = load(root/"research_runs/initial-coverage-calendar.json")["sessions"]
        state = monitoring(snap,sessions,utc_now())
    except (OSError, ValueError, KeyError, TypeError):
        st.warning("Unable to verify loss monitoring coverage.")
        return
    if state is None:
        return
    if state["overdue"]:
        st.warning("No shared valuation in the last five minutes of this session. The last recorded return may be stale.")
    with st.expander("Strategy loss monitoring"):
        st.write(f"Stop threshold · USD {state['floor']:.2f}")
        if state["distance"] is not None:
            st.write(f"At last shared valuation · USD {state['distance']:+.2f} relative to threshold")
        if state["latest"]:
            st.caption(f"{state['count']} shared valuations today · Last recorded {int(state['age'])} seconds ago.")
        else:
            st.caption("Awaiting today's first shared valuation.")
        if state["longest"] is not None:
            st.caption(f"Longest interval between recorded valuations today · {state['longest']/60:.1f} minutes.")
        if state["blocks"]:
            st.dataframe([{"Blocked check":b["reason"],"Cycles":b["cycles"],
                           "Last seen":local_time(b["last_seen"])} for b in state["blocks"]],
                         hide_index=True, width="stretch")
        st.caption("The local worker checks the stop using sampled prices. Missing quotes, pauses and downtime can delay detection or exits. The threshold does not guarantee an exit price.")


def provider_panel(db):
    from .provider_recovery import interruptions

    with st.expander("Feed interruptions and recovery"):
        st.caption("Last six hours. Each recovery marks the first successful check after a failure. Order controls show any current trading hold.")
        try:
            with db.connect() as connection:
                events = interruptions(connection, utc_now())
            if not db.providers_healthy():
                st.warning("Some active feeds have missing or unsuccessful checks.")
        except sqlite3.Error:
            st.caption("Feed history unavailable.")
            return
        if not events:
            st.caption("No failed checks recorded in this window.")
            return
        rows = []
        for event in events:
            start, end = event["start"], event["end"]
            rows.append({"Feed": event["provider"], "First error": event["reason"],
                         "Failures": event["failures"], "First seen": local_time(start.isoformat()),
                         "Recovered": local_time(end.isoformat()) if end else "Awaiting success",
                         "Seconds to recovery": round((end-start).total_seconds()) if end else None})
        st.dataframe(rows, hide_index=True, width="stretch")


@st.fragment(run_every=30)
def panel(path, root):
    from .monitor_freshness import warning
    notice = warning(root, utc_now())
    if notice:
        st.warning(notice)
    db = Database(path)
    snap = read_trial_snapshot(db, TRIAL)
    report = snap["report"]
    if report["status"] == "not_armed":
        st.info("No paper trial is armed.")
        return
    session = Path(os.environ.get("FINANCE_AI_RUNTIME_SESSION", root/"logs"/"goal-paper-session.json"))
    runtime = runtime_snapshot(session, root)
    step = (runtime.get("cycle") or {}).get("prospective_trial") or {}
    pause = token(db)
    control = snap.get("execution_control") or {}
    held = control.get("frozen") and control.get("reason") != PAUSE
    with st.container(horizontal=True):
        st.badge("Paper only", color="blue", icon=":material/science:")
        st.badge("Worker " + runtime["status"].replace("_", " "),
                 color="green" if runtime["status"] == "running" else "orange")
        st.badge("Paused" if pause else "Safety hold" if held else report["status"].capitalize(),
                 color="orange" if pause or held else "blue")
        if st.button("Refresh", icon=":material/refresh:"):
            coverage_rows.clear()
            studies.clear()
            st.rerun()
    with st.expander("Verify fills and holdings with Alpaca"):
        from .paper_crosscheck import check as verify_paper
        from .form4_forward import clients as paper_clients
        st.caption("Read-only snapshot. Compares recorded fills and total account shares for trial symbols. Other strategies holding the same symbol can cause differences. Prices for the performance chart still come from paired observations.")
        ready = bool(snap["orders"]) and all(o["status"]=="filled" for o in snap["orders"])
        if not ready:
            st.caption("Verification is available when all recorded orders are filled.")
        if st.button("Check paper account",disabled=not ready):
            st.session_state.pop("paper_verification",None)
            try:
                verified = verify_paper(snap,paper_clients()[0],db)
                st.session_state["paper_verification"] = verified
            except Exception:
                st.warning("Could not verify paper account records. Check the connection and retry.")
        previous = st.session_state.get("paper_verification")
        if previous:
            st.caption("Last manual check at "+previous["checked"])
            if previous["ok"]:
                st.success("Fills and holdings matched at this check. No open orders for these symbols.")
            else:
                st.warning("A fill, position or open order needs review. Check again after any trading activity settles.")
            st.dataframe(previous["positions"],hide_index=True,width="stretch")
            st.dataframe(previous["fills"],hide_index=True,width="stretch")
            if previous.get("prices"):
                st.caption("Value change shows the effect of replacing each trial midpoint with the account price, keeping shares and costs fixed. Account read time is when the app received positions. The broker price may be older. These differences do not measure execution slippage.")
                st.dataframe(previous["prices"],hide_index=True,width="stretch")
            elif previous["ok"]:
                st.caption("No matching price breakdown available for this check.")
    attempt_age = runtime.get("trial_attempt_age_seconds")
    if attempt_age is not None and report["status"]=="armed":
        st.caption(f"Worker reached the paper trial {max(0,int(attempt_age))} seconds ago.")
        if attempt_age > 300:
            st.warning("No paper trial attempt recorded in the last five minutes.")
    if report["status"] == "stopping":
        st.warning("Stop requested. Positions may remain open until the worker can process exits.")
    if held:
        st.warning("Safety hold · " + str(control["reason"]))
        if control.get("reason") == "official provider health failure":
            from .trial_monitor import provider_hold_detail
            try:
                st.caption(provider_hold_detail(path))
            except (OSError, sqlite3.Error):
                st.caption("Unable to verify source checks.")
    if runtime["status"] != "running":
        st.warning(runtime["reason"])
    with st.expander("Commodity weakness | Next session vs SPY"):
        try:
            from analysis import peer_forward
            peer_rows = peer_forward.report(root)
            stats = peer_forward.summary(peer_rows)
            st.caption("Research only. A weak reading predicts DBC will trail SPY from open to close. Other days form the comparison group. Results exclude costs.")
            st.write(f"{len(peer_rows)} of 63 sessions reached | {stats['missed']} missed")
            if peer_rows:
                st.dataframe([{"Group": key, "Scored": g["scored"], "Below SPY": g["below"],
                               "Average gap (pp)": g["mean_pp"]} for key,g in stats["groups"].items()])
                st.dataframe(list(reversed(peer_rows)))
            else:
                st.info("First reading due after 3:20 p.m. Central on December 29 for the December 30 session.")
        except Exception:
            st.warning("Could not verify commodity weakness records.")
    with st.expander("Commodity breadth | 63-session forward test"):
        try:
            from analysis.breadth_forward import report as breadth_report
            study = breadth_report(root)
            st.write(f"{study['status'].capitalize()} | {study['completed']} of 3 windows scored")
            st.caption("Dec 30 to Apr 2. If fewer than three of four commodity funds rose over five sessions, replace a DBC pick with SPY. Research only.")
            if study["calls"]:
                st.dataframe(study["calls"], hide_index=True, width="stretch")
            if study["scores"]:
                st.caption("Compounded returns (%). The registered benchmark buys and sells SPY every 21 sessions. SPY held charges one entry and one exit across the full period and is shown separately.")
                st.dataframe([{"Cost (bps)":fee,**{k:round(v,3) for k,v in vals.items()}}
                              for fee,vals in study["scores"].items()],hide_index=True,width="stretch")
                st.caption("Additional comparison using the paper trader's holding rule. Keep unchanged positions and charge a final sale. This comparison does not affect the registered result.")
                st.dataframe([{"Cost (bps)":fee,"Strategy":name,"Return (%)":round(ret,3),"Fills":fills}
                              for fee,results in study["turnover"].items()
                              for name,(ret,fills) in results.items()],hide_index=True,width="stretch")
        except (OSError,KeyError,ValueError,TypeError):
            st.caption("Unable to verify commodity research records.")
    watch = root/"research_runs/dbc-bid-watch"
    if watch.exists():
        with st.expander("December 29 | DBC price checks between portfolio updates"):
            try:
                from analysis.dbc_bid_watch import estimate
                from finance_ai.afternoon_breadth import load as read_sample
                sample = read_sample(max(watch.glob("2026-*.json")))
                value = estimate(sample, snap, utc_now())
                if value is None:
                    st.caption("No current qualifying bid at page refresh.")
                else:
                    st.metric("Estimated strategy value at refresh", f"${value:.2f}")
                    st.caption(f"IEX bid ${sample['bid']:.2f} at {sample['quote']} including account cash before exit costs.")
                st.write(f"{sample['valid']} of {sample['samples']} checks passed. "
                         f"During gaps of five minutes or longer, {sample['covered']} of {sample['gaps']} checks passed.")
                st.caption(f"Last check {sample['sampled']} | {sample['errors']} errors. "
                           "Same IEX feed, sampled separately through the close. Does not affect orders or SPY comparisons.")
            except (KeyError, TypeError, OSError, ValueError):
                st.caption("Price check unavailable.")
            if (watch/"sip").exists():
                try:
                    from analysis.dbc_feed_check import report as compare_feeds
                    feeds = compare_feeds(root,snap,utc_now())
                    st.write(f"Delayed consolidated quotes through {feeds['through'][11:16]} UTC. "
                             f"Both feeds qualified on {feeds['paired']} of {feeds['samples']} checks. "
                             f"Of those, {feeds['same']} had identical bids.")
                    if feeds["paired"]:
                        st.caption(f"Largest bid difference {feeds['max_cents']:.2f} cents per share.")
                    st.caption(f"Only consolidated quotes qualified on {feeds['sip_only']} checks, "
                               f"including {feeds['extra_gap']} of {feeds['gaps']} checks during long gaps. "
                               f"Only IEX qualified on {feeds['iex_only']} checks. "
                               "This retrospective comparison excludes collection errors. Delayed prices cannot trigger a trade.")
                except (OSError,TypeError,ValueError,KeyError):
                    st.caption("Unable to verify consolidated quotes.")
    if (root/"research_runs/dbc-gap-review").exists():
        with st.expander("December 29 · Gaps in DBC loss monitoring"):
            try:
                from analysis.dbc_gap_review import report as review_gaps
                from analysis.dbc_paired_gaps import report as paired_gaps
                if st.button("Refresh delayed DBC and SPY quotes"):
                    try:
                        market = paper_clients()[1]
                        paired_gaps(root,snap,utc_now(),market)
                        review_gaps(root,snap,utc_now(),market)
                    except Exception:
                        st.warning("Unable to finish the refresh. Showing saved observations.")
                comparisons = paired_gaps(root,snap,utc_now())
                if comparisons:
                    st.write("**Strategy minus SPY during valuation gaps**")
                    st.dataframe(pd.DataFrame(comparisons).round(4),hide_index=True,width="stretch")
                    st.caption("Differences in percentage points. Last and next shown are the recorded dashboard values. Delayed consolidated quotes reprice both positions at the start, halfway through and at the end of each gap. Midpoint low uses the DBC bid and SPY ask. Midpoint high reverses those sides. A single observation cannot establish the full range during a gap.")
                reviewed = review_gaps(root,snap,utc_now())
                if reviewed:
                    st.dataframe(reviewed,hide_index=True,width="stretch")
                    st.caption("Retrospective checks of archived gaps of at least five minutes. Trade lows include both boundary minutes. Bid lows use valid two-sided quotes within each gap. Both estimates include cash and exclude liquidation fees. A gap between observations can hide a brief move. These checks cannot trigger orders.")
                else:
                    st.caption("No completed gap reviews available.")
            except (OSError,ValueError,TypeError,KeyError):
                st.warning("Unable to verify archived DBC gaps.")
    if (root/"research_runs/afternoon-breadth-v1/noon-entry.audit").exists():
        with st.expander("Afternoon sector breadth · December 29"):
            try:
                from analysis.afternoon_context import report as breadth_context
                call,comparisons = breadth_context(root,utc_now())
                st.write(f"**{call['Pick']}** · {call['Sectors ahead']} of 11 sectors ahead of SPY · {call['Status']}")
                st.caption("Recorded at 11:19 a.m. Central. The original rule picks RSP when at least six sectors lead. The nine-sector comparison is exploratory. Research only.")
                if call["Status"]=="Measured":
                    st.write(f"RSP vs SPY {call['RSP']-call['SPY']:+.4f} pp · RSP vs QQQ {call['RSP']-call['QQQ']:+.4f} pp")
                elif call["Status"] in ("Pending","Awaiting collector"):
                    st.caption("Noon entry quotes verified. The 2:50 p.m. exit can be checked after 3:06 p.m. Central.")
                st.dataframe(comparisons,hide_index=True,width="stretch")
                st.caption("Historical sample of 63 sessions. The groups overlap. Each fund buys at the ask and sells at the bid before fees. One basis point is 0.01 percentage points. The final column excludes the strongest relative day for each comparison.")
            except (OSError,ValueError,TypeError,KeyError):
                st.warning("Could not verify the afternoon forecast, its original entry prices or the historical comparison.")
    if (root/"research_runs/dbc-midday-v1/call.json").exists():
        with st.expander("DBC afternoon direction · December 29"):
            try:
                from analysis.dbc_midday import report as midday
                m = midday(root)
                st.write(f"**{m['pick']}** · Recorded {local_time(m['recorded'])} · Morning DBC minus SPY {m['signal']:+.3f} pp")
                st.caption("After mornings when DBC lagged SPY, the two historical samples disagreed. The rule requires the same direction in both samples after dropping each year in turn.")
                st.dataframe([{"Sample":name,"Sessions":v["count"],"DBC ahead":v["wins"],
                               "Mean gap (pp)":round(v["avg"],3),
                               "Lowest mean excluding one year":round(v["omit"][0],3),
                               "Highest mean excluding one year":round(v["omit"][1],3)}
                              for name,v in zip(("DBC selected","Quarterly"),m["samples"])],hide_index=True,width="stretch")
                if m["status"]=="observed":
                    st.write(f"Afternoon DBC minus SPY {m['gap']:+.3f} pp")
                elif m["status"]=="pending":
                    st.caption("Afternoon comparison due after 3:11 p.m. Central.")
                else:
                    st.caption("Insufficient matched afternoon prices.")
                st.caption("Average paired minute returns starting at 8:35 and 11:55 a.m. for the signal, then 12:30 and 2:50 p.m. Central for the outcome. At least three of five matching offsets required. Before costs. This abstention carries no accuracy credit and does not change paper positions.")
            except (OSError,ValueError,TypeError,KeyError):
                st.caption("Midday comparison unavailable.")
    if (root/"research_runs/entry-alternatives/20261229.json").exists():
        with st.expander("Why DBC was selected on December 29"):
            try:
                from analysis.entry_alternatives import report as alternatives
                funds = alternatives(root,path,snap["plan"])
                st.write("DBC ranked first by price momentum over the 126 sessions ending December 28.")
                st.dataframe(funds,hide_index=True,width="stretch")
                st.caption("The two-hour column compares hypothetical trades from 8:36 to 10:36 a.m. Central on December 29. Each fund and SPY buys at the ask and sells at the bid with 0.10% per fill. This retrospective window starts after the paper fills and does not represent account returns.")
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                st.warning("Could not verify the original entry comparison.")
    stop_panel(root, snap)
    provider_panel(db)
    main, side = st.columns([2, 1], gap="medium")
    with side, st.container(border=True):
        st.subheader("Order controls")
        st.caption("Pause blocks new paper buys and sells across this app, including exits. Existing orders may still fill. Research continues.")
        if pause:
            st.caption("Paused " + local_time(pause))
            yes = st.checkbox("Allow automatic paper orders again", key="resume"+pause)
            if st.button("Resume paper orders", disabled=not yes or bool(held), type="primary", width="stretch"):
                change(db, pause)
                st.rerun()
        elif st.button("Pause paper orders", icon=":material/pause:", width="stretch", type="primary"):
            change(db)
            st.rerun()
        with st.expander("End this trial"):
            st.write("The worker will request cancellation of pending buys and close trial positions when trading is allowed. This cannot be undone.")
            confirm = st.checkbox("End the trial and close paper positions")
            if st.button("Request stop", disabled=not confirm or bool(pause or held) or report["status"] != "armed"):
                request_trial_stop(db, TRIAL)
                st.rerun()
        st.divider()
        if not (held or pause):
            show_selection(root, snap, runtime, step)
        if (not held and not pause and step.get("next_open") and report["status"] == "armed"
                and not report.get("first_session") and runtime["status"] == "running"
                and awaiting_entry(snap["orders"])):
            st.write("**Next entry window**")
            st.caption(window_text(step["next_open"], snap["plan"]))
            st.caption("This PC must be awake. Quote and risk checks still apply.")
    with main, st.container(border=True):
        st.subheader("Strategy vs S&P 500")
        budget = snap["plan"]["initial_cash_each_leg"]
        st.caption(f"SPY tracks the index · ${budget:,.0f} per side · {snap['plan']['evaluation_sessions']} sessions")
        from .trial_pending import partial_buy_warnings
        for warning in partial_buy_warnings(snap):
            st.warning(warning)
        frame = curve(snap)
        cols = st.columns(3)
        for col, (key, label) in zip(cols, [("strategy","Strategy"), ("control","SPY")]):
            col.metric(label, "—" if frame.empty else f"{report['returns_after_modeled_costs'][key]:+.2%}")
        cols[2].metric("Difference", "—" if frame.empty else f"{report['excess_return']*100:+.2f} pp")
        if frame.empty:
            st.info(report["comparison_status"].replace("_"," ").capitalize() +
                    ". The chart starts once both allocations have a comparable valuation.")
        else:
            st.line_chart(frame, x="Time", y=["Strategy","SPY"], color=["#0D9488","#6479CF"],
                          y_label="Return (%)", height=260)
            st.caption("Last valuation · " + local_time(report["latest_mark_at"]))
            gap_panel(snap, root)
            st.download_button("Export returns", frame.to_csv(index=False), "paper-vs-spy.csv", "text/csv")
        st.caption("Paper price returns include modeled costs and exclude dividends. Differences are in percentage points.")
        st.write("**Paper orders**")
        history = []
        if not snap["orders"] and report["status"] == "armed" and not report.get("first_session"):
            from .trial_ui import opening_coverage
            try:
                history, _ = opening_coverage(path, root/"research_runs/initial-coverage-calendar.json", TRIAL)
            except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError):
                st.caption("Prior opening history unavailable.")
        note = order_note(snap["orders"], history)
        if note:
            st.warning(note[1])
        if snap["orders"]:
            st.dataframe([{k:r[k] for k in ("execution_session","symbol","side","status","filled_qty","filled_avg_price")}
                          for r in reversed(snap["orders"])], hide_index=True)
        else:
            st.caption("No orders recorded for this trial.")
    if (root/"research_runs/named-purchases/call.json").exists():
        from analysis.dec29_board import board
        st.subheader("December 29 | Afternoon research")
        research = board(root,utc_now())
        st.dataframe(research,hide_index=True,width="stretch")
        st.caption("Due times include the market data delay. Prices appear overdue five minutes after a required observation is due. Unpaired means a required quote failed checks. Abstentions and unscored observations have no return. The studies overlap and use different costs, so their returns should not be added together.")
    forecast_table(root)
    if (root/"research_runs/delayed-news-v1/call.json").exists():
        with st.expander("Additional news predictions · December 29"):
            st.caption("First matching story per ticker in both collectors with a trader start from 16:00 UTC. A five-minute lead selects the stock, otherwise SPY. The 30-minute test starts 50 minutes after the first full minute begins. Research only.")
            try:
                from analysis.news_remaining import report as news_report
                calls = news_report(root,path)
                if calls:
                    st.dataframe(pd.DataFrame(calls), hide_index=True, width="stretch")
                    st.caption("Correct compares midpoint direction. Net results cross the stock spread and charge 0.10% per fill. An SPY pick matches the benchmark. Simultaneous calls can share market moves.")
                else:
                    st.caption("No additional matches.")
            except (OSError, ValueError, TypeError, KeyError, sqlite3.Error):
                st.caption("News receipt archive unavailable.")
    if (root/"research_runs/disclosed-purchases-v1").exists():
        with st.expander("Public official purchase headlines · Search coverage"):
            try:
                from analysis.disclosed_purchases import coverage, latest_search, paused_until
                now = utc_now()
                resume = paused_until(root,now)
                if resume:
                    st.warning("Search rate limit. Automatic checks can resume after "+local_time(resume.isoformat()))
                _,history = coverage(root,now)
                if history:
                    st.caption(f"Last recorded search {local_time(history['latest'].isoformat())}. "
                               f"{history['historical']} older reports, {history['new']} published since collection began, "
                               f"{history['timely']} of those received within six hours. Missing completed search hours {history['missing']}.")
                info = latest_search(root,now)
                if info:
                    st.write(f"Latest search returned {info['total']} stories. {info['eligible']} passed time and link checks, "
                             f"{info['timely']} arrived within six hours of publication, and {info['matched']} matched the study wording.")
                    if info["newest"]:
                        st.caption("Newest eligible article published "+local_time(info["newest"]))
                    other = sorted({r["symbol"] for r in info["other"]})
                    if other:
                        st.caption("Additional purchase wording found for "+", ".join(other)+". Review only. These may duplicate other feeds.")
                else:
                    st.caption("Detailed search counts will begin with the next successful collection.")
                if info:
                    from analysis.disclosed_alternates import report as alternate_reports
                    saved = alternate_reports(root,path,now)
                    if saved:
                        st.dataframe(saved,hide_index=True,width="stretch")
                        st.caption("Alternate wording across saved searches. Each ticker, reported name and publication time counts once. Prior coverage checks the main purchase feeds over the preceding seven days. A missing match does not establish a new trade.")
                st.caption("Coverage describes this search only. An empty result cannot rule out new disclosures.")
            except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):
                st.caption("Headline search coverage unavailable.")
    if (root/"research_runs/disclosed-outcome-v1/interim-1700.json").exists():
        with st.expander("Reported purchases by a public official · December 29 interim replay"):
            try:
                from analysis.disclosed_interim import report as interim
                data = interim(root)
                st.caption("Retrospective simulation from 8:37 to 11 a.m. Central using purchase headlines about one official. The original closing study is separate. No paper orders.")
                st.write(f"**{data['original']:+.4f} pp vs SPY midpoints** · "
                         f"{data['matched']:+.4f} pp vs buying and selling SPY with the same fee rate.")
                parts = data["parts"]
                st.caption(f"Contributions in percentage points · Stocks {parts['stocks']:+.4f}, cash {parts['cash']:+.4f}, spread {parts['spread']:+.4f}, modeled fees {parts['fees']:+.4f}.")
                st.dataframe(pd.DataFrame(data["rows"]).round(4),hide_index=True,width="stretch")
                st.caption("Each slot carries 1/12 weight. Failed entry checks leave cash. Sector ETFs were matched by prior co-movement before the open. References use midpoints. Simulated trades cross the spread and pay 0.10% per fill.")
                try:
                    from analysis.disclosed_age import audit
                    ages = pd.DataFrame(audit(root))
                    matched = ages.dropna()
                    st.write("**Headline timing**")
                    st.caption(f"All 12 reports were already public for at least {ages['Trading minutes before receipt'].min():.0f} regular trading minutes when collected. These timestamps describe articles, not the transactions or original filings.")
                    st.caption(f"{len(matched)} stocks had valid quotes in both windows. The earlier replay ends five seconds before the December 28 close. The interim replay covers December 29 from 8:37 to 11 a.m. Central. These unequal windows show individual net gaps before portfolio weighting. Blank cells indicate excluded comparisons.")
                    st.dataframe(ages.round(3),hide_index=True,width="stretch")
                except (OSError,ValueError,KeyError,TypeError):
                    st.caption("Headline timing unavailable.")
            except (OSError,ValueError,KeyError,TypeError):
                st.caption("Interim disclosure comparison unavailable.")
    if (root/"research_runs/headline-tags-v1/nvda-peer-audit.json").exists():
        with st.expander("NVIDIA news vs chip peers · December 29"):
            st.caption("Direct means NVIDIA was tagged. Outside means the headline mentioned NVIDIA without a watchlist ticker tag.")
            try:
                from analysis.headline_peer_audit import audit
                st.caption("NVDA retrospective replay before costs. Peers are AMD, AVGO, INTC, MU and QCOM, equally weighted. The 30-minute window begins one minute after the initial move. Two stories cannot establish predictive value or causality.")
                st.dataframe(audit(root),hide_index=True)
            except (OSError,sqlite3.Error,ValueError,TypeError,KeyError):
                st.caption("NVDA peer comparison unavailable.")
    if (root/"research_runs/delayed-news-v1/lmt-endpoints.json").exists():
        with st.expander("Separate LMT forecast · December 29"):
            try:
                from analysis.news_endpoints import report as endpoints, coverage as endpoint_coverage
                alternate = endpoints(root)
                st.write("**Prediction · LMT ahead of SPY** · 10:54 to 11:24 a.m. Central")
                st.caption(f"Initial gap {alternate['initial']:+.4f} pp. The 10:06 minute was missing. This separate test uses only the observed 10:04 and 10:09 opens. It is excluded from the primary results.")
                if alternate["status"]=="measured":
                    st.write(f"LMT minus SPY at midpoints {alternate['price_gap_pp']:+.4f} pp · After the stock spread {alternate['spread_only_pp']:+.4f} pp · Including 0.10% per fill {alternate['stock_net_pp']:+.4f} pp.")
                elif alternate["status"]=="unpaired":
                    st.caption(news_exclusions(alternate))
                else:
                    st.caption("Awaiting delayed quotes after 11:40 a.m. Central.")
                history = endpoint_coverage(root)
                if history:
                    st.caption(f"Same time over 20 prior sessions · {history['complete']} complete, {history['interior']} missing only interior prices, {history['missing']} missing an endpoint.")
            except (OSError, ValueError, KeyError, TypeError):
                st.warning("Unable to verify the separate LMT forecast.")
    if (root/"research_runs/delayed-news-v1/cost-lmt-controls").exists():
        with st.expander("COST and LMT · trading costs on prior signals"):
            try:
                from analysis.news_break_even import archive
                controls = archive(root)
                st.caption("Same time in 20 prior sessions, regardless of news. Only early leads are evaluated. COST requires six minute prices. LMT requires both endpoints.")
                st.dataframe([{"Stock":s, "Missing signal data":v["missing"],
                               "Leads without paired quotes":v["unpaired"], "Scored leads":v["measured"],
                               "Midpoint gap (pp)":round(v["gross"],3),
                               "After spread (pp)":round(v["cross"],3),
                               "After all costs (pp)":round(v["net"],3),
                               "Net wins":v["net_wins"]} for s,v in controls.items()],
                             hide_index=True, width="stretch")
                st.caption("Average stock return minus SPY midpoints from 10:54 to 11:24 a.m. Central. The stock buys at the ask and sells at the bid with 0.10% modeled cost per fill. Small samples limit conclusions.")
            except (OSError, ValueError, KeyError, TypeError):
                st.caption("Prior signal comparison unavailable.")
    if (root/"research_runs/delayed-news-v1/exit-plan.json").exists():
        with st.expander("Holding time · COST and LMT"):
            st.caption("Separate December 29 test recorded before entry. Does holding both stocks from 10:54 a.m. until 2:50 p.m. Central improve their average net gap vs SPY compared with exiting at 11:24 a.m.? Both stocks must qualify at all three times.")
            try:
                from analysis.news_exits import report as exit_report
                exits = exit_report(root)
                if exits["checks"]:
                    st.dataframe(pd.DataFrame(exits["checks"]).replace({"Quote check":{
                        "skew":"Stock and SPY timestamps too far apart", "spread":"Spread too wide",
                        "benchmark":"Invalid SPY quote", "unavailable":"Missing or invalid stock quote",
                        "pass":"Passed"}}),hide_index=True,width="stretch")
                    if any(c["Quote check"]!="pass" for c in exits["checks"]):
                        st.warning("A required quote failed validation. This pair cannot produce a combined score.")
                if exits["status"]=="pending":
                    st.caption("Next delayed quote check · "+local_time(exits["due"]))
                elif exits["status"]=="unpaired":
                    st.caption("Incomplete quotes. No combined result.")
                else:
                    st.metric("Effect of holding longer",f"{exits['change']:+.4f} pp")
                if "rows" in exits:
                    st.dataframe([{"Stock":s,"30 minutes (pp)":r["short"],"Until late afternoon (pp)":r["long"]} for s,r in exits["rows"].items() if r],hide_index=True)
                st.caption("Both exits use stock bids after entry at the ask, with 0.10% per stock fill versus SPY midpoints. A better exit can still trail SPY.")
            except (OSError, ValueError, KeyError, TypeError):
                st.caption("Holding time comparison unavailable.")
    if (root/"research_runs/delayed-news-v1/calendar.json").exists():
        with st.expander("News forecasts · 20 sessions from December 30"):
            try:
                from analysis.news_forward import run, summary
                forecasts, coverage = run(root,path)
                st.caption("Two collectors must agree on the first eligible story for each ticker. A five-minute lead over SPY selects the stock. Otherwise the prediction keeps SPY. No paper orders.")
                st.caption("The 30-minute comparison starts 50 minutes after the first full minute begins. Stock returns include the spread and 0.10% per fill. SPY uses midpoints.")
                average = summary(forecasts)
                if average is not None:
                    st.metric("Average gap vs SPY on scored days",f"{average:+.4f} pp")
                if forecasts:
                    from analysis.news_selection import strong_pick
                    for call in forecasts:
                        if "Signal (pp)" in call:
                            call["Strong lead pick"] = strong_pick(call)
                    if any("Endpoint Pick" in r for r in forecasts):
                        st.caption("Endpoint columns track a separate forecast when interior minutes are missing. Both observed endpoints are required. A complete series recovered before entry takes priority. Endpoint results never count in the main scores.")
                    news_selection_panel(forecasts)
                    st.dataframe(pd.DataFrame(forecasts),hide_index=True,width="stretch")
                if coverage:
                    st.dataframe(coverage,hide_index=True,width="stretch")
                else:
                    st.caption("First session scheduled for December 30, 2026. Last session January 28, 2027.")
                st.caption("Only measured calls count. Calls have equal weight within each day and scored days have equal weight. Missing polls and unpriced calls can bias results.")
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                st.warning("News study archive unavailable.")
    if (root/"research_runs/ownership-13g").exists():
        with st.expander("SEC ownership disclosures · Schedule 13G"):
            st.caption("Cover pages may describe the same shares. The largest individual percentage is shown without adding ownership figures. The event date alone cannot establish a purchase. Research only.")
            try:
                from analysis.ownership_13g import review
                filings = review(root, path)
                if filings:
                    st.dataframe(filings, hide_index=True, width="stretch",
                                 column_config={"SEC":st.column_config.LinkColumn("SEC", display_text="Filing")})
                else:
                    st.caption("No matched disclosures.")
            except (OSError, ValueError, sqlite3.Error, KeyError):
                st.caption("Ownership archive unavailable.")
            if (root/"research_runs/ownership-13g/ulcc-call.json").exists():
                try:
                    from analysis.ulcc_forward import report as ulcc_report
                    check = ulcc_report(root)
                    st.write("**Research prediction · ULCC ahead of SPY**")
                    st.caption("December 29, 11:00 a.m. to 3:50 p.m. Eastern. One observation at quote midpoints. JETS tracks the airline comparison. No orders.")
                    if check["status"]=="measured":
                        st.write(f"ULCC minus SPY {check['gap']:+.3f} pp at midpoints · {check['net']:+.3f} pp after crossing the stock spread and charging 0.10% per stock fill.")
                        st.caption(f"ULCC minus JETS {check['sector']:+.3f} pp at midpoints." if check["sector"] is not None else "No qualifying JETS comparison.")
                    elif check["status"]=="unscored":
                        st.caption("Quote checks failed. No performance result.")
                        st.dataframe(pd.DataFrame(check["checks"]))
                    else:
                        entry = check["entry_checks"]
                        if entry:
                            reason = {"spread":"spread above 15 basis points", "skew":"quotes over five seconds apart",
                                      "benchmark":"SPY quote unavailable or ineligible", "unavailable":"no usable ULCC quote"}
                            if entry["ULCC"] == "pass":
                                st.caption("ULCC and SPY passed the entry checks.")
                            else:
                                st.warning("No eligible entry · " + reason[entry["ULCC"]] + ". The forecast will remain unscored.")
                        stage = "Closing" if entry else "Opening"
                        st.caption(f"{stage} quotes due after {local_time(check['due'])}.")
                except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
                    st.warning("Unable to verify the Frontier prediction.")
                try:
                    from analysis.ulcc_history import archived
                    prior = archived(root)
                    counts = prior["entry"]["counts"]
                    st.caption(f"At the same times in {prior['total']} prior full sessions, {prior['paired']} passed both checks against SPY. "
                               f"Entry exclusions included {counts.get('spread',0)} wide spreads and {counts.get('skew',0)} timing mismatches. This measures quote availability.")
                except (OSError, ValueError, KeyError, TypeError):
                    st.caption("Historical quote checks unavailable.")


    predictions(root, path)


    with st.expander("Check news delays"):
        st.caption("Compare a completed UTC day with Alpaca. The first check saves a research copy. Later checks reuse it. Forecasts and orders stay unchanged.")
        yesterday = utc_now().date() - timedelta(days=1)
        day = st.date_input("News date (UTC)", value=yesterday, max_value=yesterday)
        if st.button("Check coverage"):
            try:
                from analysis.news_reconciliation import audit
                st.session_state["news_check"] = (day, audit(day))
            except Exception as exc:
                st.session_state.pop("news_check", None)
                st.warning(f"Coverage unavailable ({type(exc).__name__}).")
        checked, result = st.session_state.get("news_check", (None, None))
        if checked == day and result:
            labels = {"within_6h":"Within 6 hours", "late":"Over 6 hours", "after_cutoff":"After UTC day",
                      "link_filtered":"Missing with ineligible link", "absent":"Missing locally",
                      "conflict":"Version or time mismatch"}
            st.dataframe([{"First capture": label, "Stories": result["articles"].get(key, 0),
                           "Target increases": result["numeric_increases"].get(key, 0)}
                          for key, label in labels.items()], hide_index=True, width="stretch")
            excluded = sum(n for key,n in result["articles"].items() if key not in labels)
            st.caption(f"{excluded} excluded for timing or symbol coverage. Delay is measured from publication. Historical data cannot establish when a story first became available.")


def render(path, root):
    st.title("Trading control center")
    st.caption("Local paper trading  /  US Central time  /  Status refreshes every 30 seconds")
    Database(path).initialize()
    panel(path, root)
