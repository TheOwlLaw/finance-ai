"""Disclosure review workspace, isolated from execution services."""
import json
import sqlite3
from .official_statements import receipt_timing, successful_purchase_searches, suffix_purchase
from .official_statements import reports, coverage_audit, purchase, purchase_audit, search_history
from pathlib import Path
import streamlit as st
from .official_trades import EXAMPLE, TradeMonitor, assess


def render_search_comparison(root):
    from analysis.purchase_search import coverage
    from .timeutils import utc_now
    try:
        report = coverage(root, utc_now())
    except (ValueError, TypeError, AttributeError, KeyError, OSError):
        st.warning("Hourly search records could not be verified.")
        return
    if not report:
        st.caption("No paired searches recorded yet.")
        return
    counts = report["counts"]
    cols = st.columns(3)
    cols[0].metric("Paired checks", report["polls"])
    cols[1].metric("Missing hours", len(report["missing"]))
    timing = report["timing"]
    opportunities = timing["timely"] + timing["late_with_poll"]
    cols[2].metric("Found within 6 hours", f'{timing["timely"]} of {opportunities}'
                   if opportunities else "No eligible reports")
    st.caption(f'{timing["backlog"]} headlines were already past the deadline when monitoring began. '
               f'{timing["no_poll"]} had no paired check during their six-hour window. '
               f'{timing["late_with_poll"]} arrived late despite a check. '
               "The rate includes only observed headlines with a check started within six hours "
               "of publication. It cannot measure undiscovered reports.")
    st.caption(f'Latest check started {report["latest"]:%b %d, %Y at %H:%M UTC}. '
               "Coverage starts with the first saved pair and excludes the unfinished hour from gaps.")
    if report["mature_seconds"]:
        blind = report["blind_seconds"]
        mature = report["mature_seconds"]
        st.caption(f"Of {mature/3600:.1f} hours with six hours of follow-up, {blind/3600:.1f} hours "
                   f"({blind/mature:.1%}) had no paired search starting in the next six hours. "
                   "This measures exposure to missed headlines, not the number of missed filings.")
    if report["missing"]:
        from .trial_ui import local_sleep_history, local_transition_history
        from .power_evidence import missing_hour_evidence
        last = report["missing"][-1]
        if report["restored"]:
            st.caption(f'Last missing hour began {last:%b %d at %H:%M UTC}. '
                       f'{report["restored"]} consecutive hourly checks recorded since then.')
        else:
            st.warning(f'No paired check recorded since the missing hour at {last:%b %d at %H:%M UTC}.')
        evidence = missing_hour_evidence(report["missing"],local_sleep_history(),local_transition_history())
        if evidence:
            st.table(evidence)
            st.caption("These rows can overlap. A clock adjustment does not establish sleep. "
                       "Missing Windows records cannot establish uptime. All gaps remain excluded.")
        else:
            st.caption("Local power and clock records unavailable.")
    st.dataframe([{"Search": name, "Found first": counts[key+"_first"],
                   "Only found here": counts[key+"_only"]}
                  for name,key in (("General","general"), ("MarketBeat","focused"))],
                 hide_index=True)
    st.caption(f'{counts["same_poll"]} timely ties. {counts["late"]} headlines arrived late. '
               "The table counts timely headlines only. Both searches use Google News. "
               "These observations cannot verify a purchase or trigger an order.")


def render(database: Path, project_root=None):
    from .trial_ui import local_sleep_history, local_transition_history
    root = database.parent
    st.title("Public official trade monitor")
    st.caption("Public disclosures • Documented connections • Evidence-led review")
    st.info("Personal trade disclosures are imported manually. Reported public statements come from the local news collector.")
    if project_root is not None:
        with st.expander("White House defense headlines | ITA vs SPY and XLI"):
            from analysis.defense_forward import PLAN, read, report as defense_report, stamp, n
            st.caption("Dec 30 to Jan 28. Research only. Reports must arrive within 15 minutes of publication and during the 24 hours ending 15 minutes before the open. At most one prediction per five sessions. The first session uses a known headline and is reported separately.")
            try:
                days = defense_report(project_root,database)
                if len(days)<len(PLAN["days"]):
                    day = PLAN["days"][len(days)]
                    candidates = read(database,stamp(day,"open")-15*n.MIN)
                    st.write(f"Preliminary matches for {day['date']} before cooldown checks | {len(candidates)}")
                    for item in candidates:
                        st.link_button(item["title"],item["url"])
                if days:
                    st.dataframe(days,hide_index=True,width="stretch")
                    st.caption("Differences in percentage points from five minutes after open to ten minutes before close. ITA and XLI pay spreads and 0.10% per side. SPY uses midpoints without costs.")
                from analysis.defense_baseline import controls, history, summarize
                signals = [d for d in days if d["sample"]=="forward" and d["status"] in ("measured","unpaired")]
                refresh = st.button("Update defense comparison prices",help="Fetch missing no-report and later-entry quotes for completed sessions.")
                from analysis.defense_timing import forward as later_quotes, historical, results
                if refresh:
                    try:
                        market = n.clients()[1]
                        controls(project_root,days,market)
                        later_quotes(project_root,days,market)
                    except Exception:
                        st.warning("Could not finish refreshing comparison prices. Showing saved observations.")
                groups = {"Forward signals":summarize(signals),
                          "No qualifying report":controls(project_root,days)}
                try:
                    groups["Prior full sessions"] = history(project_root)
                except FileNotFoundError:
                    st.caption("Historical comparison pending.")
                table = []
                for name,data in groups.items():
                    table.append({"Sample":name,"Sessions":data["total"],"Scored":data["paired"],
                                  "Beat both":data["wins"],"Mean vs SPY (pp)":data.get("spy",{}).get("avg"),
                                  "Mean vs XLI (pp)":data.get("industrials",{}).get("avg")})
                st.dataframe(table,hide_index=True,width="stretch")
                prior = groups.get("Prior full sessions",{})
                if prior.get("issues"):
                    reasons = [f"{reason.replace('first ','Entry ').replace('last ','Exit ')} ({count})"
                               for reason,count in prior["issues"].items()]
                    st.caption("Historical quote checks that failed | "+" | ".join(reasons))
                if prior.get("paired",0)>1:
                    st.caption(f"Excluding the single best session against SPY, the historical mean was {prior['spy']['omit_best']:+.3f} pp versus SPY.")
                try:
                    paired_history = historical(project_root)
                    timing = results(paired_history)
                except FileNotFoundError:
                    timing = None
                if timing and timing["cash"]:
                    st.write(f"Waiting until minute 30 qualified on {timing['late']['paired']} of {timing['late']['total']} prior days. "
                             f"Across {timing['fixed_n']} common-start days, mean differences from SPY were "
                             f"{timing['cash'][0]:+.3f} pp at minute 5 and {timing['cash'][1]:+.3f} pp at minute 30.")
                    st.caption("Timing comparison starts both portfolios in cash at minute 5. Rejected ITA entries stay in cash. The primary headline test still requires both benchmarks.")
                    from analysis.defense_attribution import report as explain_timing
                    early,late = explain_timing(project_root,paired_history)
                    labels = {"skipped":"Cash on rejected days","wait":"Later start vs SPY",
                              "sector":"ITA vs SPY before costs","spread":"Bid and ask spreads",
                              "fees":"Modeled fees","excess":"Total vs SPY"}
                    st.dataframe([{"Average contribution (pp)":label,"5 min":round(early[key],4),
                                   "30 min":round(late[key],4)} for key,label in labels.items()],
                                 hide_index=True,width="stretch")
                    st.caption(f"Average returns after costs were {early['net']:+.3f}% at minute 5, "
                               f"{late['net']:+.3f}% at minute 30 and {early['spy']:+.3f}% for SPY. "
                               f"Without each rule's best day its average was {early['net_without_best']:+.3f}% "
                               f"and {late['net_without_best']:+.3f}%, respectively.")
                later = later_quotes(project_root,days)
                if later:
                    st.dataframe(later,hide_index=True,width="stretch")
                st.caption("Prior sessions use the same trading hours and costs, regardless of news. Forward comparisons exclude the first session, cooldowns and missed decisions. A missing report can reflect incomplete coverage. Unavailable or misaligned quotes are excluded from averages.")
            except (ValueError,KeyError,TypeError,OSError,sqlite3.Error):
                st.caption("Unable to verify defense research records.")
        with st.expander("Purchase headlines without tickers"):
            from analysis.named_purchases import receipts, report, ROOT
            from .timeutils import utc_now
            try:
                found = receipts(database,utc_now())
                st.caption("Benzinga headlines matched by company name. Delay measures minutes from publication to collection. Dollar ceilings are upper bounds. Alphabet uses GOOGL as a proxy because the share class is unknown. These are unverified reports.")
                if found:
                    st.dataframe([{k:r[k] for k in ("issuer","proxy","speaker","ceiling","published","delay_min")}
                                  for r in reversed(found)],hide_index=True,width="stretch")
                else:
                    st.caption("No matching headlines yet.")
                if (project_root/ROOT/"call.json").exists():
                    result = report(project_root)
                    st.write("Dec 29, 1:15 to 2:50 PM Central | Apple and Alphabet vs SPY | "+result["status"])
                    if result["status"]=="measured":
                        st.metric("Difference after modeled costs",f"{result['gap_pp']:+.3f} pp")
                    if (project_root/ROOT/"sensitivity-plan.json").exists():
                        from analysis.named_execution import report as quote_audit
                        for stage in quote_audit(project_root)["stages"]:
                            st.write(f"{stage['label']} quote checks | {stage['control']}")
                            st.dataframe(stage["rows"],hide_index=True,width="stretch")
                            if stage["label"]=="Entry":
                                st.caption("An individual break-even bid covers the entry ask and 0.10% cost each way. Beating a rising SPY requires more. Quotes must be at most 15 seconds old, within 5 seconds of SPY and no wider than 15 basis points.")
                    from analysis.named_controls import report as control_history
                    try:
                        stats = control_history(project_root,result.get("gap_pp"))
                    except (OSError,ValueError,TypeError,KeyError):
                        st.caption("Historical quote comparison unavailable.")
                    else:
                        st.write(f"Same afternoon window on {stats['paired']} of {stats['total']} previous full sessions. "
                                 f"The pair beat SPY {stats['wins']} times and averaged {stats['avg']:+.3f} pp versus SPY.")
                        st.caption(f"Before spreads and costs, the pair beat SPY {stats['gross_wins']} times "
                                   f"and averaged {stats['gross_avg']:+.3f} pp versus SPY.")
                        if "lower" in stats:
                            st.write(f"Today's result exceeded {stats['lower']} of {stats['paired']} prior results. "
                                     f"Difference from the historical mean {stats['above_mean_pp']:+.3f} pp.")
                        for label,k in [("Apple and GOOG","alternate"),("QQQ","tech")]:
                            comp = stats[k]
                            if comp["count"]:
                                st.caption(f"Apple and GOOGL minus {label} averaged {comp['difference']:+.3f} pp "
                                           f"across {comp['count']} matched sessions.")
                        st.caption(f"Both share-class choices beat both benchmarks on {stats['full_wins']} of {stats['full_count']} fully matched afternoons.")
                    if (project_root/ROOT/"sensitivity-plan.json").exists():
                        from analysis.named_sensitivity import report as sensitivity_report
                        check = sensitivity_report(project_root)
                        st.write("Alphabet share class and benchmark check | "+check["status"])
                        if check["status"]=="measured":
                            st.dataframe([{"Apple plus Alphabet":k,"Difference (pp)":round(v,4)}
                                          for k,v in check["gaps"].items()],hide_index=True,width="stretch")
                            st.caption("Both pairs beat both benchmarks." if check["positive"]
                                       else "At least one comparison did not beat its benchmark.")
                    st.caption("Stock and QQQ returns use the ask to buy, the bid to sell and 0.10% costs each way. SPY uses midpoints without costs. Prior days can include other news. One observation cannot establish a news effect.")
            except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):
                st.caption("Unable to verify headline data.")
        with st.expander("Which search finds purchase reports sooner?", expanded=True):
            render_search_comparison(project_root)
        with st.expander("Late purchase reports vs SPY"):
            st.caption("Research only. Reports received over six hours after publication. Entry seven minutes after open, exit at close. Stock costs are 0.10% each way. Empty days may reflect gaps in coverage.")
            try:
                from analysis.late_purchases import review as late_review
                rows, details = late_review(project_root, database)
                scored = [r["gap_pp"] for r in rows if r["status"] == "scored"]
                st.metric("Mean gap vs SPY", f"{sum(scored)/len(scored):+.3f} pp" if scored else "Awaiting scores")
                st.caption(f"{len(scored)} of {len(rows)} sessions scored. Gaps are in percentage points.")
                st.dataframe(rows, hide_index=True)
                if st.checkbox("Show purchase search coverage by session"):
                    from analysis.purchase_activity import audit
                    from .timeutils import utc_now as activity_now
                    st.caption("The first eligible receipt is more than six hours after the study starts. "
                               "Count only targeted searches that start and finish within each interval. "
                               "Gaps include both edges. One hour is a diagnostic threshold. "
                               "Successful polls cannot establish that a publisher listed every report.")
                    st.dataframe(audit(project_root,database,rows,activity_now()), hide_index=True)
                if any(r["status"] == "receipt mismatch" for r in rows):
                    st.warning("Some baskets differ from the news archive and are excluded from the mean.")
                if details:
                    st.dataframe(details, hide_index=True, column_config={
                        "Source": st.column_config.LinkColumn(display_text="Review")})
            except (ImportError, OSError, KeyError, ValueError, TypeError, sqlite3.Error):
                st.warning("Late purchase study unavailable.")
            st.write("**Purchase basket vs matched sector funds**")
            st.caption("Funds are selected before the open using 21 prior sessions of returns relative to SPY. "
                       "Unmatched stocks use SPY. Only stocks pay modeled costs. Each scored day counts once.")
            try:
                from analysis.late_purchase_sectors import report as purchase_sectors
                sectors = purchase_sectors(project_root, database)
                if sectors:
                    st.dataframe(sectors, hide_index=True)
                    paired = [r["residual_pp"] for r in sectors if r["status"] == "scored"]
                    if paired:
                        st.metric("Mean stock gap vs matched funds", f"{sum(paired)/len(paired):+.3f} pp")
                        st.caption(f"{len(paired)} scored days. Missed or incomplete comparisons stay excluded.")
                else:
                    st.caption("No verified purchase basket available for comparison yet.")
            except (ImportError, OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                st.warning("Unable to verify the sector comparison.")
            st.write("**Quote comparison**")
            st.caption("Buy at the ask seven minutes after open and sell at the bid five seconds before close. Rejected allocations remain in cash. Compare with SPY midpoints. These estimates exclude fill uncertainty.")
            try:
                from analysis.late_purchase_quotes import comparison, review as quote_review
                quotes = quote_review(project_root, database)
                if quotes:
                    pair = comparison(quotes)
                    if pair:
                        st.write("**Average gap versus SPY by weighting method**")
                        st.table([{"Measured sessions":pair["days"],"Different weights":pair["changed"],
                                   "Equal per ticker":f"{pair['ticker']:+.3f} pp",
                                   "Equal per reported name":f"{pair['label']:+.3f} pp"}])
                        st.caption("Each exact official name and title in the registered headlines gets an "
                                   "equal share, split across its stocks. Name variants may split one person. "
                                   "Only sessions with different weights can distinguish these methods.")
                    st.dataframe(quotes, hide_index=True)
                else:
                    st.caption("Waiting for the first registered basket.")
            except (ImportError, OSError, ValueError, KeyError):
                st.caption("Quote comparison unavailable.")
        with st.expander("Reported purchases vs sales"):
            render_sales_pair(project_root)
        with st.expander("Additional purchase headlines • Disclosed by"):
            from analysis.disclosed_purchases import coverage as disclosed_coverage, overlaps, paused_until
            from .timeutils import utc_now as checked_now
            st.caption("Secondary reports only. A headline cannot verify ownership or the trade date. "
                       "These reports cannot trigger orders.")
            try:
                from analysis.disclosed_outcome import report as initial_report
                if (project_root/"research_runs/disclosed-purchases-v1/20261229T07Z.json").exists():
                    score = initial_report(project_root)
                    st.write("**December 29 test • Can 12 newly covered tickers beat SPY?**")
                    try:
                        from analysis.disclosed_before import report as before_receipt
                        earlier = before_receipt(project_root)
                        gaps = [r["vs SPY (pp)"] for r in earlier if r["vs SPY (pp)"] is not None]
                        if gaps:
                            st.caption(f"Before local receipt, {sum(g>0 for g in gaps)} of {len(gaps)} measurable stocks beat SPY. Mean gap {sum(gaps)/len(gaps):+.2f} pp. {len(earlier)-len(gaps)} excluded by quote checks.")
                        if st.checkbox("Show historical moves before the December 29 snapshot"):
                            st.dataframe(earlier,hide_index=True)
                            st.caption("From at least 15 minutes after reported publication and no earlier than 9:35 Eastern to five seconds before the Dec 28 close. Stock asks to bids with 0.10% costs per fill versus SPY midpoints. Price only. These moves predate collection and are excluded from forward returns.")
                    except (OSError,KeyError,ValueError,TypeError,AttributeError):
                        st.caption("Pre-receipt price comparison unavailable.")
                    st.caption("One reported official. Excludes SEIC and SPCX due to earlier coverage. "
                               "Equal weights, rejected entries held in cash, 0.10% per stock fill. "
                               "Compare 9:37 a.m. to five seconds before close Eastern against SPY midpoints.")
                    try:
                        from analysis.disclosed_entry import report as entry_review
                        opening = entry_review(project_root)
                        if opening:
                            passed = sum(row["Check"] == "pass" for row in opening if row["Ticker"] != "SPY")
                            st.caption(f"Opening snapshot · {passed} of 12 stocks passed · {(12-passed)/12:.1%} held in cash in this simulation.")
                            if any(row.get("Changed at replay") for row in opening):
                                st.warning("Opening quotes changed in the post-close replay. The score uses replay quotes.")
                            if st.checkbox("Show opening quote checks"):
                                st.dataframe(opening, hide_index=True)
                                st.caption("SPY is the benchmark. Limits are 15 seconds of quote age, 15 basis points of spread and 5 seconds between stock and benchmark quotes.")
                    except (OSError, KeyError, ValueError, TypeError, AttributeError):
                        st.caption("Opening quote review unavailable.")
                    if score["status"]=="measured":
                        st.metric("Quote estimate vs SPY",f"{score['gap_pp']:+.3f} pp")
                        st.caption(f"{score['entered']} of 12 positions passed the entry checks.")
                    else:
                        st.caption(score["status"].capitalize())
                    try:
                        from analysis.disclosed_baseline import prior, summarize
                        history = prior(project_root)
                        base = summarize(history)
                        st.caption(f"November 23 to December 22 replay using the same quote rules. "
                                   f"The basket beat SPY on {base['wins']} of {base['measured']} days "
                                   f"and averaged {base['mean_pp']:+.3f} pp versus SPY. "
                                   "Stocks were selected afterward. This measures historical variation only.")
                        if score["status"]=="measured":
                            lower = sum(r["gap"]<score["gap_pp"] for r in history)
                            st.caption(f"The December 29 gap exceeded {lower} of 21 earlier daily gaps.")
                    except (OSError,KeyError,TypeError,ValueError,AttributeError):
                        st.caption("Historical quote comparison unavailable.")
                    from analysis.disclosed_hold import forward as hold_report
                    st.caption("Five-session price comparison through January 5. Hold the December 29 basket or re-enter daily against one SPY holding. Distributions excluded.")
                    try:
                        held = hold_report(project_root)
                        if held["status"]=="measured":
                            st.write(f"Against SPY midpoints, holding returned {held['hold']:+.3f} pp and daily re-entry {held['daily']:+.3f} pp. Holding versus traded SPY returned {held['matched']:+.3f} pp.")
                        else:
                            st.caption(held["status"].capitalize())
                    except (OSError,KeyError,TypeError,ValueError,AttributeError):
                        st.caption("Five-session evidence unavailable.")
                    render_disclosed_trend(project_root)
                    try:
                        from analysis.disclosed_costs import history as prior_costs, forward as current_costs
                        def breakdown(period,parts):
                            return {"Period":period,"Stocks at midpoint":parts["stocks"],
                                    "Cash":parts["cash"],"Spread":parts["spread"],
                                    "Modeled fees":parts["fees"],"Total vs SPY":sum(parts.values())}
                        costs = [breakdown("Prior daily mean",prior_costs(project_root))]
                        current = current_costs(project_root)
                        if current:
                            costs.append(breakdown("December 29",current))
                        st.caption("Contributions to the gap versus SPY in percentage points. "
                                   "Rejected allocations stay in cash. Fees are simulated.")
                        st.table(costs)
                        from statistics import mean
                        paired_days = prior_costs(project_root,paired=True)
                        flips = sum(day["gross"]>0>=day["original"] for day in paired_days)
                        st.caption(f"Spreads and fees reduced the historical basket return by {mean(day['drag'] for day in paired_days):.3f} pp per session on average. They erased a lead over SPY on {flips} of {len(paired_days)} days.")
                        st.caption("Additional comparison assumes buying SPY at the ask and selling at the bid with the same 0.10% charge per fill. This assumes a daily round trip in SPY. The original score uses SPY midpoints.")
                        st.write(f"Against traded SPY the basket averaged {mean(day['matched'] for day in paired_days):+.3f} pp and won {sum(day['matched']>0 for day in paired_days)} of {len(paired_days)} prior sessions.")
                        if current:
                            same_day = current_costs(project_root,paired=True)
                            st.write(f"December 29 vs traded SPY {same_day['matched']:+.3f} pp. Basket spreads and fees cost {same_day['drag']:.3f} pp.")
                    except (OSError,KeyError,TypeError,ValueError,AttributeError):
                        st.caption("Cost breakdown unavailable.")
                    try:
                        from analysis.disclosed_sectors import report as sector_report
                        sector = sector_report(project_root)
                        st.caption("Sector funds matched by 21 daily moves relative to SPY before entry. "
                                   "These are statistical matches, not industry classifications.")
                        st.caption(" · ".join(f"{s} / {f}" for s,f in sector["picks"].items()))
                        st.caption("SPY remains the primary benchmark. From June 30 through December 28, "
                                   "daily sector matches tracked this basket more closely on 57 of 126 days. "
                                   "Average absolute intraday error was 0.528 pp for sector funds and 0.500 pp for SPY.")
                        if sector["status"]=="measured":
                            st.caption(f"Matched funds vs SPY {sector['peer_pp']:+.3f} pp. "
                                       f"Stocks after costs vs fund midpoints {sector['residual_pp']:+.3f} pp. "
                                       "Both baskets keep rejected positions in cash.")
                    except (OSError,KeyError,TypeError,ValueError,AttributeError):
                        st.caption("Sector comparison unavailable.")
                checked = checked_now()
                retry = paused_until(project_root,checked)
                if retry:
                    st.info(f"Provider rate limit. Searches can resume from {retry:%b %d %H:%M:%S} UTC.")
                extra, coverage = disclosed_coverage(project_root,checked)
                if coverage:
                    st.caption(f"Search began {coverage['start']:%b %d, %Y %H:%M} UTC. "
                               f"Latest search {coverage['latest']:%b %d %H:%M} UTC. "
                               f"{coverage['missing']} completed hours without a saved search.")
                    if coverage["stale"]:
                        st.warning("No successful search saved in the past hour. New disclosures may be missing.")
                    if coverage["mature_seconds"]:
                        st.caption(f"Of {coverage['mature_seconds']/3600:.2f} hours with a full six hours of follow-up, "
                                   f"{coverage['blind_seconds']/3600:.2f} had no saved search in the next six hours. "
                                   "A search does not guarantee a report was indexed.")
                    st.write(f"{coverage['historical']} reports published before tracking began. "
                             f"{coverage['new']} published since then.")
                    if coverage["new"]:
                        st.caption(f"{coverage['timely']} of {coverage['new']} new reports arrived within six hours of publication. This measures only reports found by the search.")
                    else:
                        st.caption("No new reports yet to measure delivery speed.")
                if extra:
                    st.write(f"{len(extra)} reports across {len({r['reported_name'] for r in extra})} reported names.")
                    st.caption("First search minutes measures publication to the next saved search. Earlier searches counts scans before the first match. Receipt seconds measures the matching request. Pre-tracking reports cannot establish delivery speed or the underlying trade date.")
                    from analysis.disclosed_fresh import report as fresh_report
                    fresh_rows = fresh_report(project_root,checked_now())
                    st.write("Fresh purchase test against SPY")
                    st.caption("From Dec 29 at 9:15 Eastern. Reports must arrive within six hours of publication and at least 15 minutes before an eligible open. Count a ticker once per seven days. Equal weights at 9:37 Eastern through five seconds before close, with rejected entries in cash and 0.10% per stock fill versus SPY midpoints. Research only.")
                    if fresh_rows:
                        st.dataframe(fresh_rows,hide_index=True)
                    else:
                        st.caption("No eligible fresh basket yet.")
                    try:
                        archive = reports(database,purchase) + reports(database,suffix_purchase)
                        extra = overlaps(extra,archive)
                        st.caption("Prior coverage compares the same ticker in the main collector during the seven days before receipt. Matching names and times suggest repeated coverage. Headlines alone cannot identify a transaction.")
                    except (sqlite3.Error,OSError,ValueError,TypeError,KeyError):
                        st.caption("Prior ticker coverage unavailable.")
                    st.dataframe(extra,hide_index=True,column_config={"source":st.column_config.LinkColumn("Source",display_text="Read")})
                else:
                    st.caption("No matching reports recorded.")
            except (OSError,KeyError,ValueError,TypeError,AttributeError):
                st.warning("Unable to verify the additional headline archive.")
    with st.expander("News search activity"):
        try:
            history = search_history(database)
        except (OSError,sqlite3.Error):
            st.warning("Search history unavailable.")
        else:
            if history:
                st.dataframe([{'Search':r['search_kind'].capitalize(),'Last attempt finished (UTC)':r['completed_at'],
                               'Result':r['status'],'Records seen':r['records_seen'],'Last success (UTC)':r['last_ok']}
                              for r in history],hide_index=True)
            st.caption("Counts include repeated and unrelated headlines. A missing search has no labeled attempt yet. Both broad news feeds can also supply candidates.")
    if project_root:
        with st.expander("Does the one-hour search add timely headlines?"):
            from analysis.statement_increment import report as incremental
            from .timeutils import utc_now as checked_time
            try:
                data = incremental(Path(project_root),database,checked_time())
                st.caption(f"{data['paired']} successful pairs · {data['excluded']} excluded pairs. "
                           "Only one-hour results with complete receipts enter the comparison.")
                cols = st.columns(3)
                for col,key,label in zip(cols,("extra","earlier","already_seen"),
                                         ("Only in search by deadline","Search arrived first","Trader already had it")):
                    col.metric(label,data.get(key,0))
                st.caption(f"Among additional headlines, {data.get('tracked_extra',0)} named a tracked company "
                           f"and {data.get('chip_extra',0)} mentioned chips and exports. These groups can overlap.")
                st.caption(f"{data.get('pending',0)} awaiting deadline · {data.get('conflict',0)} conflicting publication times · "
                           f"{data.get('late',0)} late. Results compare normalized headlines against the trader archive "
                           "15 minutes after publication. Topic mentions alone do not trigger orders.")
            except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,AttributeError):
                st.warning("Could not verify incremental news coverage.")
        with st.expander("Additional company mentions in public statements"):
            from analysis.statement_companies import report as company_mentions
            try:
                mentions = company_mentions(Path(project_root),checked_time())
                st.caption("Review only. These headlines mention a company and may include unrelated commentary. They do not establish endorsements or trigger trades.")
                st.caption(f"{len(mentions)} distinct headlines saved within 15 minutes of publication. Different publishers may repeat the same news.")
                if mentions:
                    st.dataframe(mentions,hide_index=True)
                    from analysis.statement_replay import outcomes
                    st.write("First hour after entry vs SPY")
                    st.caption("Historical simulation only. First mention per company per session. Entry at least 15 minutes after receipt and no earlier than 9:35 a.m. Eastern. Both sides buy at the ask and sell at the bid with 0.10% modeled cost per fill.")
                    refresh = st.button("Refresh historical quotes",key="statement_replay_refresh")
                    try:
                        scores = outcomes(Path(project_root),mentions,checked_time(),refresh)
                        if scores:
                            st.dataframe(scores,hide_index=True)
                        else:
                            st.info("Refresh historical quotes to load the session calendar.")
                    except Exception:
                        st.warning("Could not verify the historical quote comparison.")
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                st.warning("Could not verify additional company mentions.")
        with st.expander("Company mentions vs SPY | 21-session forward test"):
            from analysis.mention_forward import report as mention_report
            st.caption("December 30 through January 29. Test whether the first timely single-company mention in either broad news feed beats SPY over one hour. Both trades include spreads and 0.10% per fill. Research only.")
            try:
                from analysis.mention_health import report as feed_health
                health = feed_health(database,checked_time())
                st.caption("Past 24 hours. Recent success is the share of time with a successful feed check in the preceding 15 minutes. It cannot confirm every headline arrived. Gaps include the edges of the window.")
                st.dataframe(health,hide_index=True)
                if any(h["Minutes since success"] is None or h["Minutes since success"]>=15 for h in health):
                    st.warning("At least one feed has gone 15 minutes without a recorded success. The test may miss mentions.")
                calls = mention_report(Path(project_root),database)
                gaps = [r["Gap (pp)"] for r in calls if r["Status"]=="Measured"]
                missed = sum(r["Status"]=="Missed" for r in calls)
                st.write(f"{len(calls)} eligible | {len(gaps)} measured | {missed} missed")
                if gaps:
                    st.write(f"Mean gap {sum(gaps)/len(gaps):+.3f} pp | {sum(g>0 for g in gaps)} ahead of SPY")
                if calls:
                    st.dataframe(list(reversed(calls)),hide_index=True)
            except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,AttributeError):
                st.warning("Could not verify the company mention test.")
        with st.expander("Stock endorsements vs SPY and sector funds"):
            render_endorsements(Path(project_root),database)
        with st.expander("Direct buy recommendations vs SPY and sector funds"):
            render_endorsements(Path(project_root),database,direct=True)
    with st.expander("Reported praise for company executives"):
        from .executive_praise import review
        from .official_statements import successful_searches
        from .power_evidence import sleep_minutes
        from .timeutils import parse_timestamp
        st.caption("Secondary headlines only. Praise for an executive does not establish a stock recommendation or a purchase. No orders are generated.")
        try:
            mentions = list(review(database))
            searches = successful_searches(database, "endorsement")
        except (OSError, sqlite3.Error, ValueError, TypeError):
            st.warning("Unable to verify executive coverage.")
        else:
            if mentions:
                intervals = local_sleep_history()
                st.caption("Sleep minutes show overlap with recorded sleep on this dashboard PC. A zero can reflect missing records. Earlier searches do not establish when a publisher indexed a story.")
                st.dataframe([{"Company": r["symbol"], "Speaker": r["speaker"],
                               "Published UTC": r["published"], "Received UTC": r["observed"],
                               "Delay (min)": r["delay_minutes"],
                               "Local sleep (min)": sleep_minutes(intervals, parse_timestamp(r["published"]),
                                                                   parse_timestamp(r["observed"])),
                               "Prior endorsement search": receipt_timing(r, searches)["coverage"],
                               "Headline": r["headline"],
                               "Source": r["url"]} for r in mentions], hide_index=True,
                             column_config={"Source": st.column_config.LinkColumn("Source", display_text="Read")})
            else:
                st.caption("No qualifying headlines with verified timestamps.")
        if project_root:
            render_praise_forward(Path(project_root),database)
    with st.expander("Reported purchases without a ticker"):
        from .purchase_context import untickered
        st.caption("Secondary reports for manual verification. The ceiling is the reported upper bound. These headlines supply no ticker and never generate forecasts or orders.")
        try:
            pending = reports(database, untickered)
        except (OSError, ValueError, sqlite3.Error):
            st.caption("Purchase archive unavailable.")
        else:
            if pending:
                st.dataframe([{"First seen (UTC)": r["observed"], "Named buyer": r["speaker"],
                               "Company as reported": r["company"], "Reported ceiling": f"${r['ceiling']:,}",
                               "Source": r["url"]} for r in pending], hide_index=True,
                             column_config={"Source": st.column_config.LinkColumn(display_text="Review")})
            else:
                st.caption("No matching reports.")
    with st.expander("Additional purchase headlines"):
        from .purchase_context import DB as context_db
        from .official_watch import recent as context_history
        try:
            checked, items = context_history(context_db)
        except (OSError, ValueError, sqlite3.Error):
            st.caption("No supplemental scan available.")
        else:
            st.caption(f"Last scan (UTC) {checked}. Unverified reports only. Publication dates can be much later than transactions. Excluded from forecasts and orders.")
            if items:
                st.dataframe([{"First seen (UTC)": r["observed"], "Published": r["published"],
                               "Headline": r["title"], "Source": r["url"]} for r in items],
                             hide_index=True, column_config={"Source": st.column_config.LinkColumn(display_text="Review")})
            else:
                st.caption("No matching headlines yet.")
    with st.expander("Trump trading coverage"):
        from .official_watch import recent
        from .official_attention import context, eligibility, results, utc_now
        now = utc_now()
        try:
            latest, stories = recent()
        except (OSError, ValueError, sqlite3.Error):
            st.caption("Local review history unavailable.")
        else:
            st.caption(f"Last successful scan (UTC) {latest}. First 100 most recently discovered links. Mentions can include sales or comparisons. These reports never trigger orders.")
            if stories:
                st.dataframe([{'First seen (UTC)':r['observed'], 'Published':r['published'],
                               'Current intake':eligibility(r,now), 'Context':context(r), 'Companies mentioned':', '.join(r['mentions']),
                               'Original headline':r['title'], 'Source':r['url']} for r in stories],
                             hide_index=True, column_config={'Source':st.column_config.LinkColumn(display_text='Review')})
            else:
                st.caption("No matching headlines yet.")
        st.caption("Fresh single-company coverage predicts a larger absolute move versus SPY than the previous 20-session median. No direction is assumed. Only one observation per ticker in seven days.")
        try:
            calls = results()
        except (OSError, ValueError, KeyError, TypeError):
            st.warning("Unable to verify the attention study.")
        else:
            if calls:
                st.dataframe(calls,hide_index=True)
            else:
                st.caption("No registered attention predictions yet.")
    with st.expander("Reported stock purchases"):
        st.caption("News headlines only. Verify the ticker, buyer, trade date and ownership independently. Amount ceilings are not actual purchase amounts. No orders are generated.")
        st.caption("The forward study accepts new first versions within six hours of publication, then skips the same ticker for seven days. The archive below also includes ineligible reports.")
        try:
            completed = successful_purchase_searches(database)
            extra = reports(database,suffix_purchase)
            candidates, bands = purchase_audit(database,reports(database,purchase))
        except (OSError, ValueError, sqlite3.Error):
            st.warning("News archive unavailable.")
        else:
            st.caption("Exploratory comparison by reported upper bound. A $100,000 ceiling can include much smaller purchases. Means use scored reports only and may share trading dates.")
            st.dataframe([{'Reported ceiling':b['group'],'Registered':b['registered'],'Scored':b['scored'],
                           'Mean excess vs SPY':f"{b['mean']*100:+.2f} pp" if b['mean'] is not None else 'No scores'}
                          for b in bands],hide_index=True)
            if candidates:
                from .official_statements import purchase_timing, repeated_coverage
                repeats = repeated_coverage(candidates)
                if repeats:
                    st.write("**Repeated ticker coverage**")
                    st.caption("All matching headlines grouped for seven days from first receipt, including late reports. "
                               "Name variants can refer to one person. Repeated tickers can represent different trades.")
                    st.dataframe(repeats, hide_index=True)
                candidates, batches = purchase_timing(candidates, completed, local_sleep_history(),
                                                      local_transition_history())
                late = sum(r['late'] is True for r in candidates)
                known = sum(r['late'] is not None for r in candidates)
                st.caption(f"{late} of {known} timed reports arrived over six hours after publication. Search history only covers successful targeted purchase searches. Vendor indexing times are unknown.")
                if batches:
                    st.caption("Reports received together share one timestamp. Counts show reports with a successful purchase search between publication and receipt, and late reports whose six-hour deadline fell during recorded sleep, standby or a clock gap on this PC. Gaps do not extend the deadline.")
                    st.dataframe(batches, hide_index=True)
                st.dataframe([{'Observed (UTC)':r['observed'],'Official as reported':r['speaker'],
                               'Ticker':r['symbol'],'Reported ceiling':f"${r['ceiling']:,}" if r['ceiling'] else 'Unavailable',
                               'Delay (min)':r['delay_minutes'],'Local overlap (min)':r['local_overlap'],'Prior search':r['coverage'],
                               'Study':r['state'],'Excess vs SPY':f"{r['score']*100:+.2f} pp" if r['score'] is not None else 'N/A',
                               'Headline':r['headline'],'Source':r['url']}
                              for r in candidates[:50]],hide_index=True,
                             column_config={'Source':st.column_config.LinkColumn(display_text='Review')})
            else:
                st.caption("No matching purchase headlines in the local archive.")
            if extra:
                st.caption('Additional reports with name suffixes. Review only, excluded from registered results. Delays measure publication to receipt.')
                st.dataframe([{'Reported buyer':r['speaker'],'Ticker':r['symbol'],
                               'Delay (min)':receipt_timing(r,completed)['delay_minutes'],
                               'Observed (UTC)':r['observed'],'Source':r['url']} for r in extra[:50]],
                             hide_index=True,column_config={'Source':st.column_config.LinkColumn(display_text='Review')})
        from .company_reports import review
        try:
            unresolved = review(database)
        except (OSError, sqlite3.Error, ValueError, TypeError):
            st.caption("Company-only reports unavailable.")
        else:
            if unresolved:
                st.write("**Purchase headlines without tickers**")
                from .company_reports import directory_index, evidence
                try:
                    index = directory_index((Path(project_root)/"data" if project_root else root)
                                            / "sec_company_tickers.json")
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    index = None
                st.caption("Local SEC directory names and related headlines suggest possible symbols. "
                           "Related reports within seven days may refer to separate transactions. "
                           "A current name match cannot verify historical ownership or timing. "
                           "These reports stay outside predictions and orders.")
                lookup = None
                if st.button("Check candidate names with Alpaca", help="Read current asset names for unambiguous symbols only."):
                    from .form4_forward import clients
                    try:
                        lookup = clients()[0].asset
                    except (OSError, ValueError, RuntimeError):
                        st.warning("Paper asset directory unavailable.")
                st.dataframe([{"Reported buyer": r["speaker"], "Company": r["company"],
                               **evidence(r, matches, index, lookup),
                               "Reported ceiling": f"${r['ceiling']:,}", "Received UTC": r["observed"],
                               "Source": r["url"], "Related headlines": len(matches),
                               "Related source": matches[0]["url"] if len(matches)==1 else None}
                              for r, matches in unresolved[:50]], hide_index=True,
                             column_config={key: st.column_config.LinkColumn(display_text="Review")
                                            for key in ("Source", "Related source")})
    with st.expander("Reported support for companies and executives"):
        st.caption("Headline matches only. Verify the speaker, context and original source. Backing an executive does not imply buying shares. Coverage is limited to selected names and phrases. No orders are generated.")
        try:
            statements = reports(database)
            groups = coverage_audit(database, statements)
        except (OSError, ValueError, sqlite3.Error):
            st.warning("News archive unavailable.")
        else:
            if statements:
                st.caption("First reports group the same speaker, ticker and subject for seven days from first observation. This may merge separate remarks. A later report cannot replace a missing first result.")
                scores = [r['score'] for r in groups if r['score'] is not None]
                with st.container(horizontal=True):
                    st.metric('Reports',len(statements))
                    st.metric('First reports',len(groups))
                    st.metric('First reports scored',len(scores))
                    st.metric('Mean excess vs SPY',f"{100*sum(scores)/len(scores):+.2f} pp" if scores else 'No scores')
                st.dataframe([{'First observed (UTC)':r['observed'],'Speaker':r['speaker'],'Asset':r['symbol'],
                               'Subject':r['subject'],'Reports':r['reports'],'Study status':r['state'],
                               'Excess vs SPY':f"{r['score']*100:+.2f} pp" if r['score'] is not None else 'N/A'}
                              for r in groups[:50]],hide_index=True)
                st.caption("Individual source reports")
                st.dataframe([{'Speaker as reported':r['speaker'],'Symbol':r['symbol'],'Subject':r['subject'],
                               'Headline':r['headline'],'Recorded (UTC)':r['observed'],'Source':r['url']}
                              for r in statements[:50]],hide_index=True,
                             column_config={'Source':st.column_config.LinkColumn(display_text='Review')})
            else:
                st.caption("No matching headlines in the local archive.")
    with st.expander("Energy Department financing"):
        from .doe_financing import collect, recent
        st.caption("Manual newsroom scan of up to five linked financing releases. Flags describe the first matching paragraph. Verify terms before interpreting amounts. Research only.")
        if st.button("Scan DOE newsroom"):
            try:
                added = collect(root)
                st.caption(f"{added} new release versions saved.")
            except (OSError, ValueError, sqlite3.Error):
                st.warning("Scan incomplete. Showing saved releases.")
        for item in recent(root):
            st.link_button(item['title'],item['url'])
            st.write(item['flags'],item['amounts'])
            st.caption(f"Published {item['published']} | First recorded {item['observed']}")
            st.text(item['evidence'])
    st.caption("Flags identify patterns for human review. They do not establish insider trading, wrongdoing, or knowledge of nonpublic information.")
    monitor = TradeMonitor(root / "public_official_trades.sqlite3")
    demo = st.toggle("Explore a fictional example", value=False)
    records = EXAMPLE if demo else monitor.rows()
    if demo:
        st.warning("Fictional demonstration — these people, trades, and events are invented and are not saved.")
    reviews = [] if demo else monitor.reviews()
    latest = {}
    for review in reviews:
        latest.setdefault(review["disclosure_id"], review)
    assessed = [(row, assess(row, records)) for row in records]
    with st.container(horizontal=True):
        st.metric("Officials covered", len({r["official"] for r in records}), border=True)
        st.metric("Disclosed trades", len(records), border=True)
        st.metric("Trades flagged", sum(a["score"] > 0 for _, a in assessed), border=True)
        st.metric("Awaiting review", sum(a["score"] > 0 and latest.get(r["id"], {}).get("status", "Unreviewed") == "Unreviewed" for r, a in assessed), border=True)
    if records and not demo:
        st.caption(f"Latest import: {max(r['imported_at'] for r in records)} · This is import time, not source freshness.")
    queue, people, imports, method = st.tabs(["Review queue", "People and connections", "Import disclosures", "Method and sources"])
    with queue:
        with st.container(horizontal=True):
            official = st.selectbox("Official", ["All officials"] + sorted({r["official"] for r in records}))
            priority = st.selectbox("Priority", ["All priorities", "Elevated", "Review", "No rule triggered"])
            status = st.selectbox("Review status", ["All statuses", "Unreviewed", "Investigating", "Explained", "Escalated"])
            symbol = st.text_input("Security", placeholder="Filter by symbol").strip().upper()
        filtered = [(r, a) for r, a in assessed
                    if (official == "All officials" or r["official"] == official)
                    and (priority == "All priorities" or a["priority"] == priority)
                    and (status == "All statuses" or latest.get(r["id"], {}).get("status", "Unreviewed") == status)
                    and (not symbol or symbol in r["symbol"])]
        filtered.sort(key=lambda pair: (-pair[1]["score"], pair[0]["id"]))
        if not filtered:
            st.info("No matching disclosures. Import public records or turn on the fictional example to explore the review workflow.")
        else:
            st.dataframe([{"ID": r["id"], "Official": r["official"], "Owner": r["owner"], "Security": r["symbol"],
                           "Action": r["action"], "Trade date": r["trade_date"], "Disclosed": r["disclosed_date"],
                           "Amount (USD)": f"${r['amount_low']:,}–${r['amount_high']:,}",
                           "Priority": a["priority"], "Review score": a["score"],
                           "Status": latest.get(r["id"], {}).get("status", "Unreviewed")}
                          for r, a in filtered], hide_index=True)
            chosen = st.selectbox("Inspect disclosure", [r["id"] for r, _ in filtered])
            row, result = next((r, a) for r, a in filtered if r["id"] == chosen)
            with st.container(border=True):
                st.subheader(f"{row['symbol']} · {result['priority']}")
                st.write(f"{row['owner']} · {row['relationship']} · {row['office']}")
                st.write(f"Trade {row['trade_date']} → disclosed {row['disclosed_date']} ({result['disclosure_lag_days']} days)")
                from .disclosure_returns import cutoff, compare
                if not demo and cutoff(row):
                    st.caption(f"Research only · First opening after {cutoff(row)} through the 21st close. "
                               "Uses the later of disclosure and local import dates in New York. "
                               "Stock costs 0.10% each way. SPY has no modeled costs.")
                    if st.button("Compare purchase with SPY"):
                        try:
                            sample = compare(row)
                        except Exception:
                            st.warning("Unable to verify the calendar, broker clock or all 21 matched prices.")
                        else:
                            st.write(f"{sample['entry']} to {sample['exit']}")
                            if "gap_pp" in sample:
                                cols = st.columns(3)
                                cols[0].metric("Stock after costs", f"{sample['stock']:+.2%}")
                                cols[1].metric("SPY", f"{sample['spy']:+.2%}")
                                cols[2].metric("Difference", f"{sample['gap_pp']:+.2f} pp")
                            else:
                                st.info("Waiting for the 21st close and price reporting delay.")
                for flag in result["flags"]:
                    st.write("• " + flag)
                if not result["flags"]:
                    st.write("No configured rule triggered. This is not a clearance or an assessment of legality.")
                st.caption(result["missing_context"])
                st.link_button("Open disclosure evidence", row["source_url"])
                if row.get("relationship_source_url"):
                    st.link_button("Open relationship evidence", row["relationship_source_url"])
                if row.get("event"):
                    st.write(f"Linked event: {row['event']['title']} · {row['event']['date']}")
                    st.link_button("Open event evidence", row["event"]["source_url"])
                st.caption(f"Rules: {result['rule_version']} · Links are importer-supplied and have not been independently verified.")
                if not demo:
                    with st.form("review_" + chosen):
                        options = ["Unreviewed", "Investigating", "Explained", "Escalated"]
                        previous = latest.get(chosen, {})
                        new_status = st.selectbox("Set review status", options, index=options.index(previous.get("status", "Unreviewed")))
                        note = st.text_area("Evidence notes / alternative explanations", value=previous.get("note", ""))
                        if st.form_submit_button("Save review"):
                            monitor.review(chosen, new_status, note)
                            st.rerun()
                    history = [r for r in reviews if r["disclosure_id"] == chosen]
                    if history:
                        st.dataframe(history, hide_index=True)
                st.download_button("Download evidence packet", json.dumps({"disclosure": row, "assessment": result,
                                   "reviews": [r for r in reviews if r["disclosure_id"] == chosen]}, indent=2),
                                   file_name="disclosure-review.json", mime="application/json")
    with people:
        st.subheader("Documented people and relationships")
        st.caption("Only people present in imported disclosures appear here. Relationships carry no score by themselves.")
        connections = {(r["official"], r["office"], r["owner"], r["relationship"], r.get("relationship_source_url", r["source_url"])) for r in records}
        if connections:
            st.dataframe([dict(zip(["Official", "Office", "Owner", "Relationship", "Evidence"], r)) for r in sorted(connections)],
                         hide_index=True, column_config={"Evidence": st.column_config.LinkColumn("Evidence")})
        else:
            st.info("No people covered yet. Add disclosures with source links to begin monitoring.")
    with imports:
        st.subheader("Import public disclosures")
        st.write("Upload a JSON array using the template below. Amounts are disclosed USD ranges, not estimated trade values. "
                 "Use stable IDs for individual transactions, and new IDs for amendments. Non-self owners require relationship_source_url. "
                 "Optional events require a title, date, matching symbol, and source_url.")
        st.download_button("Download fictional format example", json.dumps(EXAMPLE, indent=2), "disclosure-format-example.json", "application/json")
        upload = st.file_uploader("Disclosure JSON", type=["json"])
        if upload is not None:
            st.caption("Imports are atomic. Identical IDs and data are skipped; changed data with an existing ID is rejected.")
            if st.button("Validate and import", disabled=demo, type="primary"):
                try:
                    count = monitor.import_records(upload.getvalue())
                    st.session_state["official_import_result"] = f"Imported {count} new disclosures."
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        if "official_import_result" in st.session_state:
            st.success(st.session_state.pop("official_import_result"))
    with method:
        st.subheader("Transparent review rules")
        st.dataframe([{"Signal": "Trade 0–14 days before linked event", "Points": 35},
                      {"Signal": "At least 3 owner/security trades in trailing 30 days", "Points": 20},
                      {"Signal": "Disclosed lower amount bound ≥ $100,000", "Points": 15},
                      {"Signal": "Disclosure delay > 45 days", "Points": 15}], hide_index=True)
        st.write("Elevated: 50+ points. Review: 1–49. Zero: no rule triggered. Scores are uncalibrated review priorities, "
                 "not probabilities of wrongdoing. Timing is retrospective and uses supplied event links; same-day ordering is unknown. "
                 "Repetition uses only imported trades and can be inflated by amendments. The optional SPY comparison for imported purchases is independent of review scores.")
        st.write("Coverage starts with manually normalized public disclosures; it is not a complete watchlist or real-time feed. "
                 "No automated source polling, email alerts, identity resolution, or amendment reconciliation is connected yet. "
                 "Review notes are local and append-only; they do not have authenticated reviewer identities.")
        st.markdown("Official source starting points: [House disclosures](https://disclosures-clerk.house.gov/FinancialDisclosure) · "
                    "[House guidance](https://ethics.house.gov/financial-disclosure/) · "
                    "[Senate disclosure guidance](https://www.ethics.senate.gov/public/index.cfm/financialdisclosure)")
        st.caption("Check source access and reuse terms before building a collection adapter. Disclosure delay is not itself evidence of insider trading.")


def render_disclosed_trend(root):
    try:
        from analysis.disclosed_trend import report
        rows, paired = report(root)
    except (OSError,KeyError,TypeError,ValueError,AttributeError):
        st.caption("Prior trend comparison unavailable.")
        return
    st.markdown("**Were the disclosed stocks already beating SPY?**")
    st.caption("December 29 groups use the 21-session return through December 22. "
               "Earlier groups reset at each prior close. Gaps compare intraday returns "
               "with SPY using the same quote and cash rules as the full basket.")
    st.dataframe(rows,hide_index=True)
    if paired["days"]:
        st.caption(f"On {paired['days']} earlier days with both groups measured, prior leaders "
                   f"beat the other group {paired['wins']} times. Their average difference was "
                   f"{paired['gap']:+.3f} pp. The stock list was chosen later, so this comparison "
                   "cannot establish a disclosure effect.")


def render_praise_forward(root,database):
    from analysis.praise_forward import report
    st.markdown("**Executive praise versus SPY and sector peers**")
    st.caption("December 29 to January 28. First timely praise per company and session. "
               "Both publication and receipt must fall within the study, at most 15 minutes apart. "
               "Simulated entry 15 minutes after receipt or at 9:35 Eastern, whichever is later. "
               "Exit five seconds before close. Quotes include spreads and we deduct 0.10% per fill.")
    with st.expander("Company-first support headlines"):
        from analysis.company_first import review as company_first
        from .timeutils import utc_now
        st.caption("Secondary reports naming a company before the official. Verify the original statement before drawing conclusions. These matches are separate from the registered study and cannot trigger orders.")
        try:
            matches = company_first(database,utc_now())
            if matches:
                st.dataframe(matches[:30],hide_index=True,column_config={
                    "Source":st.column_config.LinkColumn("Source",display_text="Report")})
            else:
                st.caption("No qualifying company-first headlines in the trader news archive.")
        except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
            st.caption("Company-first review unavailable.")
        try:
            from analysis.company_first_rss import review as targeted_review
            latest,extra = targeted_review(root,utc_now())
            if latest:
                st.caption(f"Separate hourly search completed {latest[0]:%b %d %H:%M UTC}. "
                           f"{latest[1]} headlines checked in that search. {len(extra)} matching reports since monitoring began. Reports may overlap the trader archive.")
                if extra:
                    st.dataframe(extra[:30],hide_index=True,column_config={
                        "Source":st.column_config.LinkColumn("Source",display_text="Report")})
                from analysis.company_first_forward import results
                tracked = results(root, extra, utc_now())
                st.caption(f"{len(tracked)} eligible stock sessions in the hourly search. "
                           "Only reports received within 15 minutes of publication qualify. "
                           "First per stock per session, scored separately against SPY and a sector ETF "
                           "using ask to bid and 0.10% costs each way. Research only.")
                if tracked:
                    st.dataframe(tracked, hide_index=True)
                delayed = results(root, extra, utc_now(), delayed=True)
                st.caption(f"{len(delayed)} stock sessions in a separate test for reports arriving "
                           "over 15 and up to 60 minutes after publication. Same costs and benchmarks. "
                           "Both tests can include the same stock on the same day.")
                if delayed:
                    st.dataframe(delayed, hide_index=True)
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            st.caption("Independent company-first search unavailable.")
    try:
        from analysis.praise_coverage import audit
        from .trial_ui import local_sleep_history
        from .timeutils import utc_now
        checks = audit(database,local_sleep_history(),utc_now(),root)
        st.dataframe([{"Period":period,"Search":source,"Successful":r["success"],"Other results":r["other"],
                       "Covered (%)":round(r["percent"],1),"Uncovered hours":round(r["missed_minutes"]/60,1),
                       "Longest gap (h)":round(r["longest_minutes"]/60,1),
                       "Sleep overlap (h)":None if r["sleep_overlap"] is None else round(r["sleep_overlap"]/60,1)}
                      for (period,source),r in checks.items() if r],hide_index=True)
        st.caption("Coverage counts publication times followed by a successful targeted search within "
                   "15 minutes, including overnight. Only completed windows count. Other feeds can "
                   "supply stories, and indexing delays can hide them. Sleep records may be incomplete.")
        if ("Past seven days","Independent") in checks:
            st.caption("The latest full hour ends 15 minutes ago. The independent archive began "
                       "December 23. Either combines both search logs and counts overlapping time once. "
                       "Independent receipts are for comparison only. Only trader reports enter the primary study.")
        if checks[("Study","Trader")] is None:
            st.caption("The first study coverage window ends December 29 at 09:30 UTC.")
    except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
        st.caption("Targeted search coverage unavailable.")
    try:
        from analysis.praise_yield import audit as headline_audit
        from .timeutils import utc_now
        counts = headline_audit(root,utc_now())
        st.caption(f"Independent RSS since study start. {counts['receipts']} dated receipts, "
                   f"{counts['repeats']} repeated titles, {counts['unique']} distinct titles. "
                   f"{counts['stale']} distinct titles arrived over 15 minutes late.")
        st.caption(f"{counts['attributed']} distinct titles matched official support or executive praise. "
                   f"{counts['timely']} matched timely executive praise. "
                   "This diagnostic groups identical wording across publishers for seven days. "
                   "It cannot verify a statement or change the study selections.")
    except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
        st.caption("Independent headline breakdown unavailable.")
    try:
        rows = report(root,database)
        if rows:
            st.dataframe(rows,hide_index=True)
        else:
            st.caption("No eligible reports recorded yet.")
    except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
        st.warning("Could not verify the executive praise comparison.")
    try:
        from analysis.praise_independent import report as independent_praise
        extra = independent_praise(root,database)
        st.markdown("**Independent search comparison**")
        st.caption("Separate results use RSS publication dates and completed searches. "
                   "Leads require the same URL, headline and publication time for both picks. "
                   "Positive means the independent search was earlier. Change compares its excess "
                   "return with the trader study for that report. No orders are sent.")
        if extra:
            st.dataframe(extra,hide_index=True)
        else:
            st.caption("No eligible independent reports recorded yet.")
    except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
        st.caption("Independent search comparison unavailable.")


def render_sales_pair(root):
    from analysis import official_sales_pair as pair
    from analysis.official_sales_prior import prior, summarize
    if not (root/pair.sales.ROOT/"paired.json").exists():
        st.caption("No paired study registered.")
        return
    try:
        data = pair.check(root,write=False)
        call = pair.plan(root)
    except (OSError, ValueError, KeyError, TypeError):
        st.warning("Could not verify the paired study.")
        return
    st.write(f"December 29, 2026 · Headlines attributed to {call['speaker']}")
    st.caption("Both groups simulate buying the stocks. Delayed headlines do not verify ownership or trade dates. No orders are placed.")
    rows = []
    for key in ("purchases","sales"):
        names = call["baskets"][key]
        result = data.get("details",{}).get(key,{})
        gap = result.get("gap_pp") if result.get("entered") else None
        rows.append({"Group":key.title(),"Stocks":len(names),"Entered":result.get("entered"),
                     "vs SPY (pp)":round(gap,3) if gap is not None else None,"Symbols":", ".join(names)})
    st.dataframe(rows,hide_index=True,width="stretch")
    st.caption("Excluded from both groups because of conflicting reports · "+", ".join(call["baskets"]["excluded"]))
    if data.get("purchase_minus_sale_pp") is not None:
        st.metric("Purchases minus sales",f"{data['purchase_minus_sale_pp']:+.3f} pp")
    elif data.get("status"):
        st.info("Pending · Quote evaluation starts at 4:16 pm ET on December 29.")
    else:
        st.warning("No valid paired result. Check entry counts and exit quote coverage.")
    st.write("Before publication · November 23 through December 22")
    try:
        history = prior(root)
        stats = summarize(history)
    except (OSError, ValueError, KeyError, TypeError):
        st.caption("Waiting for a verified 21-session reference sample.")
        return
    if stats["paired"]:
        a,b,c = st.columns(3)
        a.metric("Purchase group wins",f"{stats['wins']} / {stats['paired']}")
        b.metric("Mean difference",f"{stats['mean_pp']:+.3f} pp")
        c.metric("Median difference",f"{stats['median_pp']:+.3f} pp")
        st.caption(f"Mean daily difference from SPY · Purchases {stats['purchase_pp']:+.3f} pp · Sales {stats['sale_pp']:+.3f} pp")
    missing = [r["date"] for r in history if r["gap"] is None]
    if missing:
        st.caption("Incomplete pairs excluded · "+", ".join(missing))
    st.caption("These stocks were selected later. This retrospective sample measures pre-existing differences. Each group pays the spread and 10 basis points per fill. Rejected allocations stay in cash.")
    from analysis.official_sales_costs import history as historical_costs, forward as forward_costs
    try:
        previous = historical_costs(root)
        current = forward_costs(root)
        if previous:
            labels = {"stocks":"Stock moves vs SPY", "cash":"Cash vs SPY",
                      "spread":"Bid-ask spread", "fees":"Modeled fees"}
            table = []
            for key,label in labels.items():
                row = {"Purchases minus sales":label,"Prior daily mean (pp)":round(previous[key],4)}
                if current is not None:
                    row["December 29 (pp)"] = round(current[key],4)
                table.append(row)
            st.dataframe(table,hide_index=True,width="stretch")
            st.caption("Positive values favor purchases. Stock moves use quote midpoints and the original allocation weights. Cash reflects the return missed or loss avoided on rejected entries.")
    except (OSError, ValueError, KeyError, TypeError):
        st.warning("Could not reconcile the return breakdown with the recorded results.")


def render_endorsements(root,database,*,direct=False):
    from analysis.endorsement_quotes import report
    if direct:
        st.caption("Explicit buy language only. Some headlines also qualify for the broader study. Avoid counting them twice.")
    st.caption("Dec 29, 2026 – Jan 28, 2027 · Reported stock support by public officials. "
               "Headlines do not verify personal trades. This study submits no orders.")
    try:
        data = report(root,database,write=False,direct=True) if direct else report(root,database,write=False)
        rows = data["rows"]
        scored = [r for r in rows if r["Status"]=="Measured"]
        st.caption(f"{len(rows)} registered · {len(scored)} measured · {data['missed']} missed deadlines · "
                   f"{data['conflicts']} conflicting reports")
        if scored:
            a,b,c = st.columns(3)
            for column,key,label in ((a,"vs SPY (pp)","Mean vs SPY"),(b,"vs peer (pp)","Mean vs sector")):
                column.metric(label,f"{sum(r[key] for r in scored)/len(scored):+.3f} pp")
            wins = sum(r["vs SPY (pp)"]>0 and r["vs peer (pp)"]>0 for r in scored)
            c.metric("Beat both",f"{wins} / {len(scored)}")
            st.caption("Each measured prediction has equal weight. Differences are in percentage points. "
                       "Overlapping predictions can share the same market move.")
        elif not rows:
            st.info("Waiting for the first qualifying headline registered before entry.")
        if rows:
            st.dataframe(rows,hide_index=True,width="stretch")
        st.caption("Entry times are UTC. Simulated purchases use the ask and exits use the bid near the close. "
                   "Each side includes 10 basis points of costs. Conflicts retain the original prediction.")
    except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
        st.warning("Could not verify the endorsement evidence. Results withheld.")
