"""Local paper-trial monitoring. Rendering never contacts a broker or sends orders."""
from __future__ import annotations

from datetime import timedelta
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import sqlite3
from .storage import Database
from .trial_ledger import execution_costs, gap_attribution
from .momentum_context import load_context
from .skew_evaluation import evaluate as evaluate_skew
from .tagged_news import latest as latest_news
from .headline_study import scorecard
from .import_context import import_context
from .official_deals import read_deals
from .timeutils import parse_timestamp,utc_now
from .trial_ledger import read_trial_snapshot,request_trial_stop
from .trial_monitor import runtime_snapshot
from .trial_distributions import cached_estimate

LOCAL=ZoneInfo('America/Chicago')


@st.cache_data(ttl=5,max_entries=8,show_spinner=False)
def load_trial(database_path: str, trial_id: str):
    return read_trial_snapshot(Database(Path(database_path)),trial_id)


def local_time(value: str | None) -> str:
    parsed=parse_timestamp(value)
    return parsed.astimezone(LOCAL).strftime('%b %d, %I:%M %p %Z') if parsed else 'Not recorded'


def window_text(next_open: str, plan: dict) -> str:
    opened=parse_timestamp(next_open)
    if opened is None: return 'The next entry window is not recorded yet.'
    start=(opened+timedelta(minutes=plan['entry_window_start_minutes_after_open'])).astimezone(LOCAL)
    end=(opened+timedelta(minutes=plan['entry_window_end_minutes_after_open'])).astimezone(LOCAL)
    exchange = ZoneInfo('America/New_York')
    eastern = f"{start.astimezone(exchange):%H:%M} to {end.astimezone(exchange):%H:%M} ET"
    utc = f"{start.astimezone(ZoneInfo('UTC')):%H:%M} to {end.astimezone(ZoneInfo('UTC')):%H:%M} UTC"
    return f"{start.strftime('%a, %b %d')} · {start.strftime('%I:%M')}–{end.strftime('%I:%M %p %Z')} | {eastern} | {utc}"


def render_cash_returns(snapshot, supplemental):
    from .trial_distributions import return_comparison
    comparison = return_comparison(snapshot, supplemental)
    if comparison is None:
        st.warning("The distribution comparison could not be reconciled with the ledger.")
    else:
        st.dataframe([{"Allocation": r["label"], "Price return": f"{r['price']:+.2%}",
                       "Cash accrued": f"${r['cash']:.4f}",
                       "Estimated return with cash": f"{r['adjusted']:+.2%}"}
                      for r in comparison["rows"]], hide_index=True)
        st.metric("Estimated difference with distributions", f"{comparison['gap']*100:+.2f} pp")
        if comparison["reversal"]:
            st.warning("Including estimated cash distributions changes which allocation leads.")
        st.caption("Both returns include modeled trading costs. Cash distributions are gross and held without reinvestment.")


def entry_dates(snapshot):
    """Include earlier exposure even if the initial strategy target changed."""
    entry = snapshot['report'].get('entry_comparison')
    if not entry:
        return []
    baseline = parse_timestamp(entry['observed_at'])
    dates = {baseline.astimezone(LOCAL).date()}
    for order in snapshot['orders']:
        if order['side']=='buy' and order['filled_qty']>0:
            stamp = parse_timestamp(order['filled_at'])
            if stamp and stamp<=baseline:
                dates.add(stamp.astimezone(LOCAL).date())
    return sorted(dates)


@st.cache_data(ttl=60, max_entries=4, show_spinner=False)
def opening_coverage(database_path, path, trial_id):
    from .initial_coverage import local_rows
    return local_rows(database_path, path, trial_id, utc_now())


@st.cache_data(ttl=900)
def local_sleep_history():
    from .power_evidence import local_sleep
    return local_sleep()


@st.cache_data(ttl=900)
def local_transition_history():
    from .power_evidence import local_transitions
    return local_transitions()


def show_openings(database_path, root, trial_id):
    from .power_evidence import overlap
    from .timeutils import parse_timestamp
    calendar = root / "research_runs/initial-coverage-calendar.json"
    try:
        rows, through = opening_coverage(database_path, calendar, trial_id)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError):
        st.caption("Opening history unavailable. Refresh the calendar with python -m analysis.initial_coverage.")
        return
    if utc_now().astimezone(LOCAL).date().isoformat() > through:
        st.warning("Opening calendar expired. Run python -m analysis.initial_coverage to refresh it.")
    if not rows:
        return
    gaps = sum(r["target"] == "no decision" for r in rows)
    with st.expander(f"Initial entry history | {gaps} of {len(rows)} windows without a recorded decision"):
        st.caption("Only completed windows through the first trial session. A missing decision differs from an explicit cash target. Poll counts measure collector activity. Partial fills count once per order.")
        st.caption("Portfolio checks count recorded trial valuations during the entry window. "
                   "Confirmed restrictions have a first or last observation inside it. "
                   "Uncertain restrictions span the window without an exact observation inside it.")
        intervals = local_sleep_history()
        events = local_transition_history()
        st.caption("Modern Standby uses matched start and end events. A recorded boot means Windows started during the window. Clock gaps show forward adjustments of at least one minute, which do not establish sleep.")
        st.caption("Sleep overlap uses the last 256 Windows wake records on this dashboard host. Missing records cannot establish uptime. Refreshes every 15 minutes.")
        st.dataframe([{"Session": r["session"], "Polls": r["poll_starts"],
                       "Portfolio checks": r["window_marks"],
                       "Confirmed restrictions": ", ".join(r["window_blocks"]).replace("_", " ") or "--",
                       "Uncertain restrictions": ", ".join(r["uncertain_blocks"]).replace("_", " ") or "--",
                       "Clock gap": overlap(events["jumps"] if events else None,
                                            parse_timestamp(r["window_start"]), parse_timestamp(r["window_end"])),
                       "Modern Standby": overlap(events["standby"] if events else None,
                                                 parse_timestamp(r["window_start"]), parse_timestamp(r["window_end"])),
                       "Boot recorded": ("Unavailable" if events is None else
                                         "Yes" if any(parse_timestamp(r["window_start"]) <= t <= parse_timestamp(r["window_end"])
                                                      for t in events["boots"]) else "None found"),
                       "Sleep overlap": overlap(intervals, parse_timestamp(r["window_start"]),
                                                parse_timestamp(r["window_end"])),
                       "Target": r["target"], "Decision": r["decision_status"] or "—",
                       "Orders": r["orders"], "Orders with fills": r["orders_with_fills"],
                       "Session restrictions": ", ".join(r["blocks"]).replace("_", " ") or "—"}
                      for r in rows], hide_index=True)
        st.caption(f"Local calendar through {through} · Updates every minute while open")


@st.cache_data(ttl=60)
def commodity_snapshot(project_root):
    from analysis.commodity_forward import refresh
    return refresh(read_only_root=project_root)


@st.fragment(run_every=60)
def commodity_panel(project_root):
    try:
        data = commodity_snapshot(project_root)
        rows = []
        if data["completed"]:
            for fee in ("10", "30"):
                scores = data["scores"][fee]
                gap = 100 * (scores["challenger"] - scores["spy"])
                rows.append({"Cost per trade": f"{int(fee)/100:.1f}%",
                             "Commodity switch": f"{scores['challenger']:+.2%}",
                             "Rotation": f"{scores['rotation']:+.2%}", "SPY": f"{scores['spy']:+.2%}",
                             "Switch vs SPY": f"{gap:+.2f} pp"})
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        st.warning("Commodity comparison unavailable. Check the registration and local results.")
        return
    with st.expander(f"Commodity switch simulation | {data['completed']} of {data['total']} sessions"):
        st.caption(f"{data['start']} to {data['end']} | Initial selection {data['initial']}. "
                   "Simulated returns use adjusted opening and closing prices. No orders are sent.")
        if data.get("missing_since"):
            st.warning(f"Waiting for local results from {data['missing_since']}. The tracker checks every 15 minutes.")
        window = data.get("collection")
        if window:
            if window["overdue"]:
                st.error(f"Missing input at the {window['before']} ET open. "
                         "This study can no longer pass its timing rule.")
            else:
                st.caption(f"Next input available from {window['ready']} ET. "
                           f"Collect before {window['before']} ET.")
        if data.get("late_inputs"):
            st.warning("Ineligible for a prospective pass. Late inputs for " + ", ".join(data["late_inputs"]))
            reviews = data.get("late_reviews")
            if reviews:
                st.caption(f"Late inputs coincided with {len(reviews['challenger'])} scheduled "
                           f"commodity decisions and {len(reviews['rotation'])} rotation decisions. "
                           "All late inputs count against the study, including those during fixed holds.")
        if rows:
            st.write(f"Cumulative returns through {data['through']}")
            st.dataframe(rows, hide_index=True)
        elif not data.get("missing_since"):
            st.info("Waiting for the first session. Results are due 30 minutes after the close.")
        st.caption("The switch must beat both rotation and SPY at both cost levels with all inputs on time.")
        if rows:
            try:
                from analysis.commodity_replay import audit
                checks = audit(Path(project_root))
                if len(checks)!=data["completed"]+1 or checks[-1]["session"]!=data["through"]:
                    raise ValueError("Session mismatch")
                st.write("**Independent return check**")
                st.caption("Each row compares a separate market download with the original prices, signal and cumulative returns at both cost levels. The first row predates entry. A price revision can leave the signal unchanged.")
                st.dataframe(checks, hide_index=True)
                if any(r.get("signal") is False or r.get("returns") is False for r in checks):
                    st.warning("At least one archived signal or return could not be reproduced.")
            except (ImportError, OSError, ValueError, KeyError, TypeError, ArithmeticError):
                st.caption("Independent return check unavailable.")
        if data["status"] == "complete":
            st.write("Final result exceeded both benchmarks." if data["passed"] else "Final result did not meet all criteria.")


def settlement_panel(database_path, project_root):
    from .official_deals import settlements
    feeds = {}
    now = utc_now()
    with st.expander("SEC enforcement headlines"):
        from analysis.sec_direct import report as sec_report
        try:
            last,newest,count,news,results = sec_report(Path(project_root),now)
            if last and newest:
                if (now-last).total_seconds()<=2700:
                    feeds["SEC"] = results
                st.caption(f"Last scan {local_time(last.isoformat())} · {count} distinct releases · Latest publication {local_time(newest.isoformat())}")
                if (now-last).total_seconds()>2700:
                    st.warning("The SEC scan is more than 45 minutes old.")
                if not news:
                    st.caption("No tracked company matched the direct enforcement headline rules.")
            else:
                st.caption("Waiting for SEC releases.")
            if news:
                st.dataframe(news[::-1][:30],hide_index=True,column_config={
                    "Source":st.column_config.LinkColumn("Source",display_text="SEC release")})
            if results:
                st.dataframe(results,hide_index=True)
            st.caption("Research only. The first scan is a baseline. New charges or settlements naming tracked companies must arrive within 30 minutes of publication. Simulations start at least 15 minutes after receipt and compare with SPY and a sector fund after costs. Charges are allegations.")
        except (ValueError,OSError,KeyError,TypeError,ArithmeticError):
            st.warning("Unable to verify the SEC release archive.")
    with st.expander("FTC enforcement headlines"):
        from analysis.ftc_direct import report as ftc_report
        try:
            last,count,news,results = ftc_report(Path(project_root),now)
            if last:
                if (now-last).total_seconds()<=2700:
                    feeds["FTC"] = results
                st.caption(f"{count} distinct releases reviewed through {local_time(last.isoformat())}. The first scan is a baseline. Only new same-day reports naming one tracked company qualify.")
                if (now-last).total_seconds()>2700:
                    st.caption("The last feed check is more than 45 minutes old.")
            else:
                st.caption("Waiting for the first FTC scan.")
            if news:
                st.dataframe(news[::-1][:30],hide_index=True,column_config={
                    "Source":st.column_config.LinkColumn("Source",display_text="FTC release")})
            if results:
                st.dataframe(results,hide_index=True)
            st.caption("Research only. One observation per stock per session, starting at least 15 minutes after receipt and no earlier than 9:35 Eastern. Reported actions can be allegations. White House recaps may overlap.")
        except (ValueError,OSError,KeyError,TypeError,ArithmeticError):
            st.warning("Unable to verify the FTC archive.")
    with st.expander("White House settlement reports"):
        st.caption("Reports with the same company, agency and amount within 30 days are grouped. The earliest local receipt can be later than the original enforcement action. Review only.")
        try:
            records = read_deals(database_path, settlements)
        except (ValueError, OSError, sqlite3.Error):
            st.warning("Settlement archive unavailable.")
            return
        if not records:
            st.caption("No qualifying reports in the archive.")
        for item in records[:10]:
            st.write(f"{item['symbol']} · {item['agency']} · ${item['dollars']:,}")
            st.caption(f"First seen {local_time(item['observed'].isoformat())} · {len(item['sources'])} source articles")
            for i,url in enumerate(item["sources"],1):
                st.markdown(f"[Read White House article {i}]({url})")
        try:
            from analysis.settlement_quotes import report
            from analysis.settlement_timing import CASE_URL, comparison
            rows = report(Path(project_root),records,now)
            feeds["White House"] = rows
            timing = comparison(Path(project_root),records,now)
            if timing:
                st.markdown(f"Google’s [FTC case record]({CASE_URL}) is dated Dec 16, 2026. The White House recap reached the archive after the Dec 17 close.")
                st.caption("Both sessions are retrospective. The first uses the next session after the case date. The archive had no verified agency receipt at that time. These are two views of one event.")
                st.dataframe(timing,hide_index=True)
                rows = [r for r in rows if r["Sample"]!="Historical"]
            if rows:
                st.dataframe(rows,hide_index=True)
            if rows or timing:
                st.caption("Simulated price returns from the later of 9:35 Eastern or 15 minutes after receipt through five seconds before close. After-hours reports use the next session. Buy at ask, sell at bid, with 0.10% costs each way. The historical example was selected after publication. Other news can affect these returns.")
        except (OSError,ValueError,KeyError,TypeError,ArithmeticError):
            st.warning("Unable to verify the settlement price comparison.")
    with st.expander("Do enforcement reports predict underperformance?"):
        from analysis.enforcement_score import combine
        st.caption("The prediction is that the company will trail both SPY and its sector fund by the closing quote. Research only. A correct prediction does not measure a short trade’s profit.")
        if len(feeds)!=3:
            st.caption("Waiting for verified records and recent SEC and FTC scans.")
            return
        try:
            combined,stats = combine(feeds)
        except (ValueError,KeyError,TypeError):
            st.warning("Unable to reconcile enforcement observations.")
            return
        if combined:
            st.dataframe(combined[::-1],hide_index=True)
        else:
            st.caption("No qualifying forward observations yet.")
        if stats:
            st.write(f'{stats["measured"]} measured across {stats["days"]} sessions · {stats["hit"]:.1f}% behind both')
            st.caption(f'Mean gap vs SPY {stats["spy"]:+.2f} pp · vs sector fund {stats["peer"]:+.2f} pp. Each measured session receives equal weight.')
        st.caption("One result per stock per session. Earliest eligible entry wins, with ties resolved in SEC, FTC, White House order. Failed quotes stay unscored. Recaps on later dates may involve the same action.")


@st.fragment(run_every=15)
def trial_panel(database_path: str, project_root: str, trial_id: str):
    try:
        snapshot=load_trial(database_path,trial_id)
    except (OSError,ValueError,KeyError) as exc:
        st.error(f'The trial ledger could not be read: {exc}')
        return
    report=snapshot['report']
    if report['status']=='not_armed':
        st.info('No prospective paper trial is armed. A preview and healthy account reconciliation are required before arming it.')
        return
    plan=snapshot['plan']
    root=Path(project_root)
    session=Path(os.environ.get('FINANCE_AI_RUNTIME_SESSION',str(root/'logs'/'goal-paper-session.json')))
    runtime=runtime_snapshot(session,root)
    cycle=runtime.get('cycle') or {}
    step=cycle.get('prospective_trial') or {}
    signal=snapshot['signal'] or {}
    control=snapshot.get('execution_control') or {}
    target=signal.get('target')
    selected=target or ('Cash' if signal else 'Awaiting signal')
    with st.container(horizontal=True):
        st.badge(report['status'].replace('_',' ').capitalize(),color='blue')
        st.badge('Worker verified' if runtime['status']=='running' else runtime['status'].replace('_',' ').capitalize(),
                 color='green' if runtime['status']=='running' else 'orange')
        if st.button('Refresh',icon=':material/refresh:',key='trial_refresh'):
            load_trial.clear(); st.rerun()
    if control.get('frozen'):
        st.error('Shared execution is frozen: '+str(control.get('reason') or 'Review required.'))
        if control.get('reason') == 'official provider health failure':
            from .trial_monitor import provider_hold_detail
            try:
                st.caption(provider_hold_detail(database_path))
            except (OSError, sqlite3.Error):
                st.caption('Unable to verify source checks.')
    elif runtime['status']!='running':
        st.warning(runtime['reason'])
    if report["status"] == "armed" and runtime.get("alive") and "trial_attempt_age_seconds" in runtime:
        age = runtime["trial_attempt_age_seconds"]
        longest = runtime["longest_interval_seconds"]
        window = 60 * (plan["entry_window_end_minutes_after_open"] -
                       plan["entry_window_start_minutes_after_open"])
        detail = f"Last trial check started {age:.0f} seconds ago."
        if longest is not None:
            detail += f" Longest gap across the last {runtime['check_intervals']} intervals was {longest:.0f} seconds."
        if max(age, longest or 0) >= window:
            st.warning(detail + " A gap this long could span the entire entry window. "
                       "Check opening coverage to see whether a window was missed.")
        else:
            st.caption(detail + " Timing covers this worker only. A check does not establish a fill.")
    if report['status']=='stopping':
        st.warning('Stop requested. The worker will cancel pending buys and close trial positions during an open-market cycle.')
    elif report['status'] in ('stopped','completed'):
        st.info('This trial has ended. It will not restart automatically.')
    elif step.get('status')=='waiting_market_open' and step.get('next_open'):
        prefix = 'Execution paused. Scheduled window ' if control.get('frozen') else 'Waiting for market open. Next entry window: '
        st.info(prefix+window_text(step['next_open'],plan),icon=':material/schedule:')
        if report['status']=='armed' and not report.get('first_session'):
            if os.name == "nt" and not control.get("frozen"):
                from .entry_power import observation
                power = observation(step["next_open"],utc_now())
                if power:
                    (st.warning if power[0] else st.caption)(power[1])
                from .entry_calendar import reminder
                event = reminder(step["next_open"], plan, utc_now())
                if event:
                    st.caption("Keep this PC awake and signed in through the window. "
                               "Import this one-time reminder on a device that will be awake. "
                               "It won't wake the PC or update if the schedule changes.")
                    st.download_button("Download entry reminder", event,
                                       file_name="paper-entry.ics", mime="text/calendar",
                                       on_click="ignore")
            from .entry_report import summary as entry_summary
            try:
                note = entry_summary(root, step['next_open'], utc_now(), plan)
                if note:
                    (st.warning if note[0]=='warning' else st.caption)(note[1])
            except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
                st.warning("Unable to verify the next entry check.")
    elif step.get('status') == 'entry_window_elapsed':
        st.warning('The entry window has closed with a rebalance still due. The worker will check again next session.')
    elif step.get('status') in ('risk_gate_blocked','global_execution_blocked','error','unresolved_order_waiting'):
        st.warning('Worker action: '+step['status'].replace('_',' ')+'. '+str(step.get('reason') or step.get('error') or 'Review the order journal.'))
    elif step.get('status'):
        st.caption('Latest worker step: '+step['status'].replace('_',' ')+'.')
    if report['status'] == 'armed' or report.get('first_session'):
        show_openings(database_path, root, trial_id)
    from .trial_pending import pending_decision, shared_exposure
    pending = pending_decision(snapshot)
    if pending:
        st.warning(pending[0])
        st.dataframe(pending[1], hide_index=True, width="stretch")
        st.caption("Holdings include partial fills and prior sessions. The worker checks outstanding orders before retrying. Do not submit duplicates.")
    if snapshot.get('blocks'):
        with st.expander('Recent paper trial restrictions'):
            st.caption('Up to 30 reasons grouped by observation date and status. Counts are worker checks. A later check may have succeeded. Offline periods leave no observations.')
            st.dataframe([{'First check':local_time(r['first_seen']),'Last check':local_time(r['last_seen']),
                           'Reason':r['reason'],'Checks':r['cycles']} for r in snapshot['blocks']],hide_index=True)
    with st.container(horizontal=True):
        st.metric('Selected asset',selected,border=True)
        st.metric('Rule','126-session momentum',border=True)
        st.metric('Rotation','Every 21 sessions',border=True)
    if signal:
        st.caption(f"Signal uses completed closes through {signal['signal_session']}. Times are shown in US Central time. The view refreshes every 15 seconds.")
    show_horizon(Path(project_root),report.get("plan_hash"))
    age=runtime.get('cycle_age_seconds')
    if age is not None and age>=0:
        st.caption(f'Last completed worker cycle: {int(age)} seconds ago.')

    comparison_status=report['comparison_status']
    if comparison_status=="awaiting_matched_entry":
        from .trial_ledger import unmatched_entry
        exposure = unmatched_entry(snapshot)
        if exposure:
            labels = {"strategy":"Momentum","control":"SPY control"}
            positions = ", ".join(f"{qty:.9g} {name}" for name,qty in exposure["positions"].items())
            status = exposure["order_status"] or "no buy order recorded"
            st.warning(f"Only one allocation shows shares in the paper ledger. {labels[exposure['leg']]} holds "
                       f"{positions} with ${exposure['cash']:.2f} cash remaining. "
                       f"{labels[exposure['other']]} buy status is {status.replace('_',' ')}.")
            st.caption("Broker updates can arrive late. The return comparison stays pending until both allocations have a shared valuation.")
    measured=comparison_status=='measured'
    awaiting={'awaiting_fills':'Awaiting fills', 'awaiting_matched_entry':'Awaiting matched entry',
              'awaiting_valuation':'Awaiting valuation'}
    latest=snapshot['marks'][-1] if snapshot['marks'] else None
    with st.container(horizontal=True):
        for leg,label in (('strategy','Momentum value'),('control','SPY control value')):
            book=report['books'][leg]
            value=f"${latest[leg+'_equity']:,.2f}" if measured else (f"${book['cash']:,.2f} cash" if not book['positions'] else 'Awaiting valuation')
            change=f"{report['returns_after_modeled_costs'][leg]:+.2%}" if measured else None
            st.metric(label,value,delta=change,border=True)
        st.metric('Return difference',f"{report['excess_return']*100:+.2f} pp" if measured else awaiting[comparison_status],border=True)
    exposure_check = shared_exposure(snapshot)
    if exposure_check:
        if exposure_check["partial"]:
            st.warning("An opening order ended with a partial fill. The comparison below shows how position size affected returns.")
        if exposure_check["reversal"]:
            st.warning("Equal starting exposure changes which side led after the first shared valuation.")
        with st.expander("How much did position size affect performance?"):
            st.write(f"Share values at the first shared valuation were {exposure_check['strategy']:.2f} USD for the strategy and {exposure_check['control']:.2f} USD for the SPY control.")
            st.write(f"Change in the return gap since then was {exposure_check['actual']:+.4f} pp. With equal exposure it would have been {exposure_check['equal']:+.4f} pp. Position size contributed {exposure_check['size_effect']:+.4f} pp.")
            st.caption("Both sides start with the smaller share value and leave the balance in cash. Differences use the original budget per side. This excludes the entry gap and assumes unchanged positions, with no extra trades or fees.")
    dates = entry_dates(snapshot) if measured else []
    if len(dates)>1:
        st.warning(f'Entry spanned {dates[0]} through {dates[-1]}. The account return difference includes price changes before both allocations were valued together.')
        entry = report['entry_comparison']
        with st.container(horizontal=True):
            st.metric('Difference at first shared valuation', f"{entry['initial_gap']*100:+.2f} pp",border=True)
            later = entry['subsequent_excess']
            st.metric('Difference over shared period',f'{later*100:+.2f} pp' if later is not None else 'Awaiting next valuation',border=True)
        st.caption('The shared period starts at '+local_time(entry['observed_at'])+'. Each allocation uses its own value at that time as its starting point.')
    if measured:
        st.caption('Last valuation: '+local_time(report['latest_mark_at'])+'. Price returns include modeled costs; dividends are excluded.')
    else:
        st.caption('Returns appear after the first completed entry and a valuation that includes all recorded fills.')

    with st.container(border=True):
        st.subheader('Momentum vs SPY')
        if measured:
            frame=pd.DataFrame(snapshot['comparison_marks'])
            frame['Time']=pd.to_datetime(frame['observed_at'],utc=True).dt.tz_convert(LOCAL)
            frame['Momentum']=frame['strategy_equity']
            frame['SPY control']=frame['control_equity']
            st.line_chart(frame,x='Time',y=['Momentum','SPY control'],y_label='Virtual equity ($)',height=280)
        else:
            st.info('The comparison chart starts with the first valued paper positions. Each allocation begins with $100.')
        with st.expander("Shared-period returns vs SPY and QQQ"):
            render_qqq(root, snapshot)
        if measured and report.get('entry_comparison'):
            entry = report['entry_comparison']
            gap = report['first_fill_skew_seconds']
            later = entry['subsequent_excess']
            with st.expander('How much of the gap was present at entry?'):
                st.caption('First shared valuation at '+local_time(entry['observed_at']))
                with st.container(horizontal=True):
                    st.metric('Time between entry fills', f'{gap:.1f} s' if gap is not None else 'Cash target')
                    st.metric('Gap at first valuation', f"{entry['initial_gap']*100:+.2f} pp")
                    change = entry.get("later_gap")
                    st.metric("Change in gap since then", f"{change*100:+.2f} pp" if change is not None else "Awaiting next valuation")
                st.caption("The initial gap includes price moves and modeled costs before both positions were valued. "
                           "Add the change since then to recover the current return difference. Both use the original allocations.")
                if later is not None:
                    st.caption(f"Rebasing each allocation to its own first shared value gives a return difference of "
                               f"{later*100:+.2f} pp over the shared period. This separate comparison excludes the initial gap.")
        st.caption('Exploratory forward test. The earlier historical robustness checks were not met, and market outperformance remains unproven.')

    if measured:
        with st.expander('Cash distributions · supplemental estimate'):
            supplemental = cached_estimate(database_path, snapshot)
            if not supplemental:
                st.info('No recent distribution check matches this session and its fills.')
            elif supplemental['status'] != 'provisional':
                st.warning('Corporate actions require review. Distribution estimate withheld.')
            else:
                render_cash_returns(snapshot, supplemental)
                if supplemental['evidence']:
                    st.dataframe([{'Asset':e['action']['symbol'], 'Book':e['leg'],
                                   'Ex-date':e['action']['ex_date'], 'Eligible shares':e['shares'],
                                   'USD per share':str(e['action']['rate']), 'Gross USD':e['amount']}
                                  for e in supplemental['evidence']],hide_index=True)
                else:
                    st.caption('No eligible cash distributions appeared in the latest provider response.')
                st.caption('Checked ' + local_time(supplemental['checked']) +
                           '. Gross estimates may change as delayed records arrive. Accruals do not increase paper buying power.')

    volume = cycle.get('sector_volume')
    if volume:
        with st.expander('Sector volume | Five-session SPY forecast'):
            st.caption('Research only. The forecast calls for a positive SPY return from the December 18 open through the December 24 close, after 10 bp per side.')
            if volume['status'] == 'unavailable':
                st.warning('Sector volume results unavailable. Check registration and market data.')
            else:
                n = volume['completed']
                st.progress(n/volume['total'], text=f"{n} of {volume['total']} sessions measured")
                if n:
                    label = 'Final' if volume['status'] == 'complete' else 'Interim'
                    st.metric(f"{label} SPY return through {volume['through']}", f"{volume['returns']['SPY']:+.2%}")
                    st.caption(' · '.join(f"SPY minus {s} {v*100:+.2f} percentage points" for s,v in volume['gaps'].items()))
                if volume['status'] == 'complete':
                    st.write('Forecast correct' if volume['positive'] else 'Forecast missed')

    dollar = cycle.get('dollar')
    if dollar:
        with st.expander('Dollar signal | SPY versus DBC'):
            if dollar['status']=='unavailable':
                st.warning('Dollar comparison unavailable. Check the registration and market data.')
            else:
                n = dollar['completed']
                st.progress(n/dollar['total'], text=f"{n} of {dollar['total']} sessions measured")
                st.caption('December 17 to January 19. Adjusted opening price to latest completed close, with 10 bp per side. Research only. No orders.')
                if n:
                    st.metric('SPY minus DBC through '+dollar['through'],f"{dollar['excess']*100:+.2f} percentage points")
                    st.caption(f"SPY {dollar['returns']['SPY']:+.2%} / DBC {dollar['returns']['DBC']:+.2%}")
                if dollar.get('next_check'):
                    st.caption('Next eligible update at '+local_time(dollar['next_check']))
    from .open_comparison import ROOT as comparison_root, history as quote_history
    if (Path(project_root)/comparison_root/'registration.json').exists():
        with st.expander('Opening quotes | 21 sessions vs SPY'):
            st.caption('Dec 18, 2026 to Jan 21, 2027 at 09:35 Eastern. Simulated price returns (%) from the entry ask to each bid, less 10 bp per side. The 50/50 portfolio starts equally in SPY and QQQ. Excludes dividends and split adjustments. No orders.')
            try:
                comparison = quote_history(Path(project_root))
                if comparison:
                    st.dataframe(comparison[::-1], hide_index=True)
                    if comparison[-1]['Status'] in ('Interim','Final'):
                        from .open_distributions import display as distributions
                        try:
                            checked, estimates = distributions(Path(project_root),comparison)
                            st.caption('Supplemental estimate through '+comparison[-1]['Date']+
                                       '. Includes gross ordinary cash distributions after entry, without reinvestment. Provider data can arrive late. Checked '+checked)
                            st.dataframe(estimates,hide_index=True)
                        except (ValueError, KeyError, OSError, TypeError):
                            st.warning('Distribution estimate pending or requires review. Check corporate actions before comparing price returns.')
                else:
                    st.caption('Waiting for the first delayed quote check.')
            except (ValueError, KeyError, TypeError, OSError):
                st.warning('Unable to verify the scheduled quote comparison.')
    leadership = cycle.get('leadership')
    if leadership:
        with st.expander('Fixed allocations vs SPY'):
            if leadership['status']=='unavailable':
                st.warning('The fixed allocation comparison could not be verified this cycle.')
            else:
                n = leadership['completed']
                st.progress(n/leadership['total'], text=f"{n} of {leadership['total']} sessions measured")
                st.caption('Market data simulation only. Initial equal weights drift. Each fund pays 10 basis points at entry and modeled sale.')
                if n:
                    returns = leadership['returns']
                    st.metric('SPY and QQQ vs SPY',f"{100*(returns['control']-returns['SPY']):+.2f} pp")
                    st.caption('Through '+leadership['through'])
                    labels = {'control':'SPY + QQQ','SPY':'SPY','mix':'RSP + QQQ','QQQ':'QQQ','RSP':'RSP'}
                    st.dataframe([{'Allocation':label,'Return':f"{returns[key]:+.2%}",
                                   'Maximum drawdown':f"{leadership['drawdown'][key]:.2%}"}
                                  for key,label in labels.items()],hide_index=True)
                if leadership.get('next_check'):
                    st.caption('Next eligible update at '+local_time(leadership['next_check']))
    inventory = cycle.get('inventory') or {}
    if inventory.get('status') in ('observed','stale'):
        with st.container(border=True):
            st.subheader('US commercial crude inventories')
            st.caption(f"Week ending {inventory['week']} · Million barrels excluding strategic reserves · Research only")
            if inventory['status']=='stale':
                st.warning('The latest available report is more than nine days old.')
            if inventory['revised']:
                st.warning('The current figures differ from the first saved observation.')
            with st.container(horizontal=True):
                st.metric('Weekly change',f"{inventory['change']:+.3f}")
                st.metric('Five-year seasonal median',f"{inventory['seasonal']:+.3f}")
                st.metric('Difference from median',f"{inventory['deviation']:+.3f}")
            st.caption('Released '+local_time(inventory['released'])+' · First observed '+local_time(inventory['first_seen'])+
                       ' · Checked '+local_time(inventory['checked']))
            st.caption('The comparison uses nearby weeks from the previous five years. It does not measure analyst expectations or predict DBC returns.')
            study = inventory.get('study',{})
            if study.get('status')=='review_required':
                st.warning('Inventory study unavailable. Check the archived evidence.')
            elif study:
                st.caption(f"One-hour DBC vs SPY study · {study['measured']} measured · {len(study['pending'])} pending · {sum(study['skipped'].values())} excluded")
                if study['status']=='pricing_incomplete':
                    st.warning('Some mature observations lack verified prices. Results are incomplete.')
                if study['measured']:
                    st.dataframe([{'Inventory change':name+' seasonal median','Reports':g['n'],
                                   'Correct before costs':g.get('gross_correct'),
                                   'Cost-sensitive outcomes':g.get('sign_changes'),
                                   'Gross gap':f"{g['gross_mean']*100:+.2f} pp" if g.get('gross_mean') is not None else 'Pending',
                                   'Gap after DBC costs':f"{g['mean']*100:+.2f} pp" if g['n'] else 'Pending'}
                                  for name,g in study['groups'].items()],hide_index=True)
                    st.caption('Both gaps are averages against gross SPY. The second deducts 10 basis points per DBC fill. Cost-sensitive outcomes change sign or become a tie after costs.')
                quotes = study.get('quotes')
                if quotes and quotes.get('error'):
                    st.caption('Supplementary quote comparison unavailable.')
                elif quotes:
                    st.caption(f"Separate quote sample: {quotes['measured']} measured, {quotes['waiting']} pending, {quotes['excluded']} excluded.")
                    if quotes['measured']:
                        st.dataframe([{'Inventory change':name+' seasonal median','Reports':g['n'],
                                       'Midpoint gap':f"{g['mid']*100:+.3f} pp",
                                       'Ask to bid gap':f"{g['cross']*100:+.3f} pp"}
                                      for name,g in quotes['groups'].items() if g['n']],hide_index=True)
                        st.caption('Both funds use displayed quotes. These averages do not establish fills or replace missing trades.')
                st.caption('Research only. The hypothesis is weaker DBC performance after above-seasonal changes. The minimum sample is 30 reports with at least 10 on each side.')
    elif inventory.get('status')=='unavailable':
        st.caption('EIA inventory data unavailable. No inventory signal calculated.')

    from .research_health import checks
    collectors = checks(root,utc_now())
    issues = [r['Collector'] for r in collectors if r['Status']!='Recent']
    if issues:
        st.warning('Check research coverage for ' + ', '.join(issues))
    with st.expander('Research collector activity', expanded=bool(issues)):
        st.dataframe(collectors,hide_index=True)
        st.caption('Local logs only. A check becomes overdue two minutes after its expected interval. Recent activity cannot establish continuous coverage or paper execution.')

    with st.expander('Afternoon sector breadth'):
        from .afternoon_report import scorecard as afternoon_scores
        st.caption('RSP when at least 6 of 11 sectors beat SPY from 09:35 to noon ET, otherwise QQQ. Historical asks at 13:00 and bids at 15:50 ET. Results available after 16:06 ET. Research only, before fees and additional slippage.')
        try:
            forecasts, comparisons = afternoon_scores(root, utc_now())
        except (OSError, ValueError, TypeError, KeyError):
            st.warning('Afternoon archive could not be verified.')
        else:
            if forecasts:
                try:
                    from .afternoon_report import missing_sessions
                    from .afternoon_breadth import load as load_calendar
                    sessions = load_calendar(root/"research_runs/initial-coverage-calendar.json")["sessions"]
                    if utc_now().date().isoformat()>sessions[-1]["date"]:
                        st.caption("Afternoon coverage calendar needs refreshing.")
                    gaps = missing_sessions(sessions,forecasts,utc_now())
                    if gaps:
                        st.caption(f"{len(gaps)} full sessions without a saved forecast since the first registration. Excluded from scores. " + ", ".join(gaps))
                except (OSError,ValueError,KeyError,TypeError,IndexError):
                    st.caption("Could not verify afternoon session coverage.")
                st.dataframe(forecasts[:20], hide_index=True, column_config={
                    s:st.column_config.NumberColumn(s,format='%.3f%%') for s in ('Model','SPY','QQQ','RSP')})
                if comparisons:
                    st.caption('All measured sessions. Choosing the comparison fund counts as a tie.')
                    st.dataframe(comparisons, hide_index=True)
                else:
                    st.caption('No measured sessions yet.')
            else:
                st.caption('No afternoon forecasts recorded yet.')

        st.markdown("**Afternoon trading vs holding SPY**")
        st.caption("December 29 to January 28. Simulated price returns use the ask to buy, the bid to sell and 0.10% per fill. Distributions and interest excluded. Daily positions close at 3:50 p.m. Eastern. The other rules hold the pick or SPY between sessions.")
        try:
            from analysis.afternoon_hold import forward as afternoon_hold
            from .afternoon_breadth import load as calendar_load
            schedule = calendar_load(root/"research_runs/initial-coverage-calendar.json")["sessions"]
            held = afternoon_hold(root,schedule,utc_now())
            if held["status"]=="measured":
                st.caption(f"{held['sessions']} complete sessions through {held['through']}. The SPY row buys once and sells at the final observation.")
                st.dataframe([{"Rule":r["policy"],"Fills":r["fills"],"Return (%)":r["return_pct"],
                               "vs holding SPY (pp)":r["gap_pp"]} for r in held["results"]],hide_index=True)
                parts = held["parts"]
                st.caption(f"Daily SPY versus holding SPY contributed {parts['schedule']:+.3f} pp. The fund mix contributed {parts['allocation']:+.3f} pp. Timing contributed {parts['timing']:+.3f} pp.")
                st.caption(f"Timing compares the daily rule with the average compounded return from all ways to assign {parts['qqq']} QQQ and {parts['rsp']} RSP picks across these sessions. The mix uses hindsight.")
                if parts["qqq"] and parts["rsp"]:
                    st.caption(f"Daily rule vs splitting capital each afternoon in the observed proportions {parts['fixed_gap']:+.3f} pp. Vs a 50/50 split {parts['equal_gap']:+.3f} pp.")
                else:
                    st.caption("Only one fund has been selected. Timing cannot yet be distinguished from fund choice.")
            else:
                st.caption(held["status"])
        except (ValueError,KeyError,TypeError,OSError):
            st.caption("Unable to verify the full afternoon comparison.")

    for closing in (False, True):
        endpoint = 'five seconds before the close' if closing else 'noon'
        with st.expander(f'Premarket picks through {endpoint}'):
            from .noon_checks import table as noon_table
            st.caption(f'Quote replay using historical SIP asks at 09:36 ET and bids at {endpoint}. Hypothetical returns exclude fees and additional slippage. Separate from paper fills and the 21-session study.')
            try:
                noon_rows = noon_table(root, closing=closing)
            except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
                st.warning('Could not verify archived results.')
            else:
                if noon_rows:
                    st.dataframe(noon_rows, hide_index=True, column_config={
                        'original':'Momentum', 'target':'Cross-market', 'benchmark':'Benchmark'})
                else:
                    st.caption('No completed replays.')

    shadow = cycle.get('cross_market') or {}
    if shadow.get('status') == 'recorded':
        with st.container(border=True):
            st.subheader('Cross-market forecast')
            st.caption(f"Research only · {shadow['day']} close · No orders from this model")
            with st.container(horizontal=True):
                st.metric('Risk-adjusted trend', shadow['target'] or 'Cash')
                st.metric('126-session leader', shadow['original'] or 'Cash')
                st.metric('Sectors above 50-day average', f"{shadow['above50']} / 9")
            if shadow.get('sha'):
                with st.expander('What drives the 126-session choice?'):
                    try:
                        context = load_context(root, shadow['day'], shadow['sha'])
                        if context['original'] != shadow['original']:
                            raise ValueError('Worker and archive disagree')
                    except (ValueError, KeyError, TypeError, OSError, AttributeError):
                        st.warning('Could not verify the saved momentum inputs. Breakdown withheld.')
                    else:
                        st.caption(f"{context['positive']} of {context['universe']} eligible funds had positive 126-session returns. USO, DBA and DBB provide commodity context only.")
                        st.dataframe([{'Fund':symbol, 'First 63':f"{r['earlier']:+.2%}",
                                       'Last 63':f"{r['recent']:+.2%}", 'Full 126':f"{r['full']:+.2%}",
                                       'Last 21':f"{r['month']:+.2%}"} for symbol,r in context['rows'].items()],
                                     hide_index=True)
                        st.caption('The two 63-session returns compound to the full return. The latest 21 sessions are included in the second half.')
                        changes = context['changes']
                        st.write(f"Removing one session's return across all funds changed the choice in {len(changes)} of 126 scenarios.")
                        if changes:
                            st.caption('Most recent switches when excluding a session')
                            st.dataframe([{'Session omitted':item['day'],'Alternative':item['alternative'] or 'Cash'}
                                          for item in changes[-5:][::-1]],hide_index=True)
                        st.caption('This measures sensitivity to individual moves. The count is not a probability.')
                        gaps = context['overnight']
                        switches = sum(gaps['changes'].values())
                        st.write(f"Replaying past overnight moves changed the current choice in {switches} of {gaps['nights']} scenarios.")
                        if switches:
                            st.caption('Alternatives by count  ' + ', '.join(f'{k} ({v})' for k,v in gaps['changes'].items()))
                        st.caption('Each scenario applies one historical night across all funds while holding the starting prices fixed. The paper trial still uses closing prices.')
                        change = context['first_change']
                        if len(context.get('hurdles', {})) > 1 and 'SPY' in context['hurdles']:
                            from .momentum_scenario import render_scenario
                            render_scenario(context['hurdles'], context['original'], shadow['day'])
                        if change:
                            st.write(f"With unchanged closes, the first ranking change occurs after {change} sessions. The leader then becomes {context['flat'][change-1] or 'cash'}.")
                        else:
                            st.write('With unchanged closes, the choice stays the same for 21 sessions.')
                        st.caption('This scenario isolates older prices leaving the window. It does not forecast prices or change the rebalance schedule.')
            options = shadow.get('options', {})
            if options.get('results'):
                st.caption(f"Indicative options · {options['expiration']} expiry · Put minus call implied volatility near 25 delta. Research only.")
                st.dataframe([{'Fund':symbol, 'Put IV':f"{r['put_iv']:.2%}" if 'put_iv' in r else 'Unavailable',
                               'Call IV':f"{r['call_iv']:.2%}" if 'call_iv' in r else 'Unavailable',
                               'Difference':f"{r['skew_points']:+.2f} pp" if 'skew_points' in r else r['status'].replace('_',' ')}
                              for symbol,r in options['results'].items()],hide_index=True)
                if st.button('Check SPY loss prediction history',key='check_skew'):
                    audit = evaluate_skew(root)
                    sample = audit['nonoverlapping']
                    st.caption(f"{sample['count']} nonoverlapping windows scored · {audit['pending']} pending · {audit['missing']} missing options · {len(audit['invalid'])} invalid")
                    if audit['invalid']:
                        st.warning('Archive mismatch. Review required before interpreting results.')
                    elif audit['status']=='insufficient_evidence':
                        st.info('Waiting for 20 nonoverlapping windows including at least five losses and five nonlosses.')
                    else:
                        st.write(f"Loss ranking accuracy · Options {sample['skew_auc']:.1%} · Trailing volatility {sample['realized_auc']:.1%}")
                        st.caption('Fraction of loss and nonloss pairs where the loss had the higher risk score. Ties receive half credit.')
            elif options.get('error'):
                st.caption('Options data unavailable for this close.')
            evaluation = shadow['evaluation']
            if evaluation['status'] == 'pending':
                st.caption(f"Oldest pending forecast from {evaluation['day']} · {evaluation['completed']} of 21 sessions complete.")
            elif evaluation['status'] == 'measured':
                st.caption(f"Scored forecast from {evaluation['day']} · {evaluation['excess']*100:+.2f} pp versus SPY after modeled costs.")

    settlement_panel(database_path, project_root)
    with st.expander('White House deal announcements'):
        st.caption('Review only. Reports naming the same issuer and dollar amount within 30 days may describe one deal. Distinct deals can share a value. No orders are generated.')
        try:
            deals = read_deals(database_path)
        except (OSError, sqlite3.Error, ValueError):
            st.warning('The official article archive could not be read.')
        else:
            if not deals:
                st.caption('No qualifying company deals in the captured articles.')
            for deal in deals[:10]:
                lag = (deal['observed'] - deal['published']).total_seconds()/3600
                st.write(f"{deal['symbol']} · {deal['evidence']}")
                st.caption(f"Published {local_time(deal['published'].isoformat())} · First seen {local_time(deal['observed'].isoformat())} · Delay {lag:.1f} hours")
                for index, url in enumerate(deal['sources'], 1):
                    st.link_button(f"{deal['symbol']} {deal['dollars']:,} | Source {index} · {url.rstrip('/').split('/')[-1]}", url)

    with st.expander('Import prices'):
        try:
            reading = import_context(database_path, utc_now())
        except (OSError, sqlite3.Error):
            reading = None
        if reading:
            st.metric('Monthly change in US import prices', f"{reading['change']:+.1f}%")
            st.caption(f"Reference month {reading['month']} | First recorded locally {local_time(reading['observed'])}")
            st.caption('The first reading in the local BLS feed may be delayed or revised. It does not change paper orders.')
        else:
            st.caption('No verified monthly import price reading in the local archive.')

    with st.expander('Array Digital | AD versus SPY'):
        from .ownership_quotes import latest as ownership_latest
        st.caption('December 18–24, 2026. Research only. The original forecast uses adjusted daily prices with 10 bp per side. The separate quote check uses the first 09:35 ET ask and final bid five seconds before close, excluding fees and distributions.')
        try:
            array = ownership_latest(Path(project_root))
        except (OSError, KeyError, TypeError, ValueError):
            st.warning('Could not verify the Array comparison.')
        else:
            if array:
                bars, quotes = array['bars'], array['quotes']
                st.progress(bars['completed']/bars['total'], text=f"{bars['completed']} of {bars['total']} sessions measured")
                st.caption('Checked '+array['checked'])
                if bars['completed']:
                    st.metric('AD minus SPY through '+bars['through'], f"{100*bars['excess']:+.2f} percentage points")
                for key in ('entry','exit'):
                    if key in quotes:
                        point = quotes[key]
                        if 'error' in point:
                            st.warning(key.title()+' unavailable: '+point['error'])
                        else:
                            st.write(key.title()+' spreads · '+', '.join(f'{s} {v:.2f} bp' for s,v in point['spreads'].items()))
                            if not point['passed']:
                                st.warning('Spread above 15 bp. The quote comparison fails the liquidity check.')
                if 'excess' in quotes.get('comparison',{}):
                    st.metric('Quote replay · AD minus SPY', f"{100*quotes['comparison']['excess']:+.2f} percentage points")
            else:
                st.caption('Waiting for the first review.')

    from .chip_report import render_chip
    render_chip(Path(project_root))
    from .sector_report import render_sector
    render_sector(Path(project_root))
    from .downside_report import render_downside
    render_downside(Path(project_root))
    from .glng_report import render_glng
    render_glng(Path(project_root))
    from .xrn_report import render_xrn
    render_xrn(Path(project_root))
    from .fairfax_report import render_fairfax
    render_fairfax(Path(project_root))
    from .weekly_report import render_week
    render_week(Path(project_root))
    from .dal_report import render_comparison
    render_comparison(Path(project_root))
    from .cluster_report import render_clusters
    render_clusters(Path(project_root))

    with st.expander('Form 4 | Five-session basket versus SPY'):
        from .form4_forward import latest as form4_latest
        try:
            trial4 = form4_latest(Path(project_root))
        except (OSError, ValueError, KeyError, TypeError):
            st.warning('Could not verify the registered insider basket.')
        else:
            if trial4:
                data4, issuers4 = trial4
                result4 = data4['result']
                st.caption('December 18–24, 2026 · Equal initial weights · Adjusted open to close · 10 bp per side · Research only, no fills.')
                st.progress(result4['completed']/result4['total'], text=f"{result4['completed']} of {result4['total']} sessions measured")
                st.dataframe([{'Ticker':s, 'Filings':len(ids), 'Weight':f'{1/len(issuers4):.0%}',
                               'Return':f"{result4['returns'][s]:+.2%}" if result4['completed'] else 'Pending'}
                              for s,ids in issuers4.items()], hide_index=True)
                if result4['completed']:
                    st.metric('Basket minus SPY through '+result4['through'], f"{result4['excess']*100:+.2f} percentage points")
                    st.caption('Excess with higher stock trading costs · '+', '.join(
                        f'{k} bp per side {100*v:+.2f} pp' for k,v in result4['stress'].items()))
                st.caption('Last checked '+data4['checked'])
            else:
                st.caption('Waiting for the first basket check.')

    with st.expander('Form 4 | Quote and allocation check'):
        from .form4_liquidity import check as liquidity_check
        try:
            prior4, simulation4, _ = liquidity_check(Path(project_root))
        except (OSError, ValueError, KeyError, TypeError):
            st.warning('Prior Form 4 liquidity evidence unavailable.')
        else:
            st.caption('December 11–17 · Five sessions · Entry at 09:35 ET and exit five seconds before close. Median spreads use available quotes only. Passes require a spread of at most 15 bp and quotes within five seconds of SPY.')
            st.dataframe(prior4,hide_index=True)
            st.caption('Separate $100 simulation for December 18–24. Each company gets $25. Unused funds remain cash. Ask to bid without fees or distributions. No orders.')
            st.write(simulation4['status'])
            if 'cash' in simulation4:
                st.write(f"Cash after entry ${simulation4['cash']:.2f} · {len(simulation4['positions'])} stocks")
            if 'gap' in simulation4:
                st.metric('Simulated ending value', f"${simulation4['value']:.2f}")
                st.caption(f"SPY ending value ${simulation4['benchmark']:.2f}")

            from .form4_followup import archived
            try:
                later = archived(Path(project_root))
            except (OSError, ValueError, TypeError, KeyError):
                st.warning('Could not verify the follow-up screen.')
            else:
                if later:
                    st.markdown('**Later filings outside the registered basket**')
                    st.caption('Screened from 22:20 to 22:30 UTC on December 17. Quote counts show available observations out of five. Paired passes require both the stock and SPY to pass at entry and exit on the same date.')
                    st.dataframe(later, hide_index=True)

    with st.expander('Form 4 | Next-session liquidity screen'):
        from .form4_screen import ROOT as screen_root, load as load_screen
        from .form4_daily import history, missing_sessions
        try:
            frozen = history(Path(project_root))
            if frozen:
                st.caption('First complete screen frozen before the cutoff. Simulated ask-to-bid returns. Cash days measure sitting out. Later filings can change the live list below.')
                st.dataframe(frozen, hide_index=True)
            last = history(Path(project_root), last=True)
            if last:
                st.caption('Last complete screen captured before 09:15 Eastern. Provisional rows can change until that cutoff. This comparison uses the same liquidity and pricing rules.')
                st.dataframe(last, hide_index=True)
            missing = missing_sessions(Path(project_root), frozen, utc_now())
            if missing:
                st.warning("No forecast was recorded before the cutoff for " + ", ".join(missing)
                           + ". These sessions are excluded from returns and do not count as cash days.")
        except (OSError, ValueError, KeyError, TypeError):
            st.warning('Could not verify the frozen Form 4 archive.')
        try:
            from analysis.form4_constraints import aggregate
            checks_by_time = aggregate(Path(project_root))
            if checks_by_time["screens"]:
                st.caption(f"Liquidity checks for {checks_by_time['screens']} stock screens across {checks_by_time['sessions']} recorded sessions. Each uses five prior sessions. The calendar ends January 28, 2027. The latest complete screen replaces the first for this diagnostic only.")
                st.dataframe([{"Boundary":label,"Passed":checks_by_time[label+"_pass"],
                               "Spread over 15 bp":checks_by_time[label+"_spread"],
                               "No valid stock quote":checks_by_time[label+"_unavailable"],
                               "Time mismatch":checks_by_time[label+"_skew"],
                               "SPY failed":checks_by_time[label+"_benchmark"]}
                              for label in ("Entry","Exit")],hide_index=True)
                st.caption(f"Both checks passed on {checks_by_time['pairs']} stock-days. Counts can include repeated observations across screens.")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.caption("Liquidity history unavailable.")
        try:
            from analysis.form4_rejected_moves import review as rejected_moves
            moves = rejected_moves(Path(project_root))
            if moves:
                st.markdown("**How did stocks that failed the screen move?**")
                st.caption("Adjusted open-to-close price moves versus SPY. These estimates omit spreads and fees. Each stock needs prices on the screen date and five prior sessions. Missing stocks are excluded. The change compares the day’s gap with the same stocks’ five-day average gap.")
                st.dataframe([{"Session":r["date"],"Covered":f"{r['covered']}/{r['total']}",
                               "Beat SPY":r["wins"],"Mean gap (pp)":r["gap"],
                               "Median gap (pp)":r["median"],"Change (pp)":r["change"],
                               "Missing":", ".join(r["missing"])} for r in moves],hide_index=True)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.caption("Rejected stock price comparison unavailable.")
        if st.checkbox("Compare reported insider purchase sizes",key="form4_size_comparison"):
            try:
                from analysis.form4_amounts import audit as amount_review
                sizes = amount_review(Path(project_root))
                if sizes:
                    st.caption("Rejected stocks only. Group each session by total direct purchase value or the largest single filing per company. Groups use the median before removing missing prices. Exact median values are excluded from both groups.")
                    st.dataframe([{"Session":r["day"],"Measure":r["method"],
                                   "Above median vs SPY (pp)":r["high"],"Below median vs SPY (pp)":r["low"],
                                   "Large minus small (pp)":r["spread"],"After prior trend (pp)":r["adjusted"],
                                   "Larger won":r["wins"],"Smaller won":r["losses"],
                                   "Missing pairs":r["missing"],
                                   "Net wins range":(f"{r['min_margin']:+d} to {r['max_margin']:+d}"
                                                     if r["missing"] else f"{r['min_margin']:+d}")} for r in sizes],hide_index=True)
                    st.caption("The adjusted spread subtracts each stock's average open-to-close return relative to SPY over the previous five sessions. The range bounds larger minus smaller wins by counting every missing pair as a loss or a win. Pairs compare stocks on the same day and share observations. Ties are excluded. These price moves exclude costs and cannot establish executable returns.")
                else:
                    st.caption("Waiting for a session with multiple rejected stocks.")
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                st.caption("Unable to verify filing amounts.")
        screen_path = Path(project_root)/screen_root/'latest.json'
        if screen_path.exists():
            try:
                screened = load_screen(screen_path)
                from .strategy_experiment import NY
                if screened['session'] < utc_now().astimezone(NY).date().isoformat():
                    st.warning("Archived screen only. The next session has no updated shortlist yet.")
                st.caption(f"Session {screened['session']} · Checked {screened['checked']}")
                st.caption('Review requires fractional trading and valid paired stock and SPY quotes at both boundaries on at least three of the prior five sessions. This screen cannot submit orders.')
                if screened['rows']:
                    st.dataframe(screened['rows'],hide_index=True)
                    from .form4_diagnostics import explain
                    st.caption('Buyers count distinct reporting owner IDs, including later verified IDs. Unknown IDs count unresolved filings. Unflagged buyers exclude pending reviews and direct purchase notes mentioning employee plans or financing. This does not establish independent buying. The ten quote checks per stock cover entry and exit separately over five sessions. These diagnostics cannot change frozen picks.')
                    st.dataframe(explain(Path(project_root), screened), hide_index=True)
                else:
                    st.caption('No matching purchase disclosures for this session.')
            except (OSError, ValueError, KeyError, TypeError):
                st.warning('Could not verify the latest liquidity screen.')
        else:
            st.caption('Waiting for a completed premarket screen.')

    with st.expander('Form 4 | Recent direct purchases'):
        from .form4_intake import report as form4_report, coverage
        from statistics import median
        st.caption('Director or officer purchases of common shares within three calendar days of filing. Code P may include private transactions. Review footnotes before interpreting. Feed receipt precedes screening. No orders.')
        try:
            intake = coverage(Path(project_root))
            if intake:
                st.caption(f"24-hour intake as of {intake['checked']} · {intake['eligible']} eligible · {intake['pending']} pending including {len(intake['retries'])} failed · {intake['invalid']} invalid notices")
            delays, purchases, candidates, excluded = form4_report(Path(project_root), include_exclusions=True)
            if delays:
                st.caption(f'{len(delays)} filings checked · {purchases} with purchase rows · {len(candidates)} matches · median feed delay {median(delays):.0f} seconds')
            if candidates:
                st.dataframe(candidates[:30], hide_index=True, column_config={
                    'SEC':st.column_config.LinkColumn('SEC',display_text='Filing')})
            if excluded and st.checkbox("Show excluded purchase filings",key="form4_exclusions"):
                from collections import Counter
                counts = Counter(row['First exclusion'] for row in excluded)
                st.dataframe([{'First exclusion':reason,'Filings':n} for reason,n in counts.most_common()],
                             hide_index=True)
                st.caption("Latest 30 excluded filings. Each filing counts once. Pending downloads are separate. A footnote reference in a price field may explain a transfer without giving a price.")
                st.dataframe(excluded[:30], hide_index=True, column_config={
                    'SEC':st.column_config.LinkColumn('SEC',display_text='Filing')})
        except (OSError, ValueError, KeyError, TypeError):
            st.warning('Could not verify the Form 4 archive.')

    with st.expander('Schedule 13D | Source of funds'):
        from .ownership_review import table as ownership_table
        st.caption('Item 3 text from initial filings. Review time may follow the original headline. No purchase is inferred from ownership alone. The original filing study remains unchanged.')
        try:
            ownership_rows = ownership_table(Path(project_root))
        except (OSError, ValueError, KeyError, TypeError):
            st.warning('Could not verify the ownership review.')
        else:
            if ownership_rows:
                st.dataframe(ownership_rows, hide_index=True, column_config={
                    'SEC':st.column_config.LinkColumn('SEC',display_text='Filing')})
            else:
                st.caption('No reviewed 13D sources yet.')

    with st.expander('Headline issuer and liquidity checks'):
        from .headline_review import latest
        try:
            review = latest(Path(project_root))
        except (OSError, KeyError, TypeError, ValueError):
            st.warning('Could not verify the headline review.')
        else:
            if review:
                day, checked, rows = review
                st.caption(f'For {day}, captured {checked}. A name match alone cannot establish relevance. Quote passes require valid stock and SPY quotes at 09:35, 09:35:05 and 10:30 ET on each prior session. No orders.')
                st.dataframe(rows, hide_index=True)
            else:
                st.caption('No archived premarket review.')

    with st.expander('Headline liquidity replay'):
        from .headline_quotes import table
        st.caption('Delayed SIP replay of up to 20 archived sessions. Both quotes must pass at 09:35, 09:35:05 and 10:30 ET. Excess uses the recheck ask and exit bid for each leg. No fees or fills. Blank returns indicate failed checks.')
        try:
            checks = table(Path(project_root))
        except (OSError, ValueError, KeyError, TypeError):
            st.warning('Could not verify the historical quote archive.')
        else:
            if checks:
                st.dataframe(checks, hide_index=True)
            else:
                st.caption('No headline quote replays archived yet.')

    with st.expander('Headline returns through the close'):
        from .headline_close import table as close_table
        st.caption('Excess versus SPY in percentage points. Daily bars use the open and close with 10 bp per stock fill. Historical SIP quotes use both asks 5 minutes and 5 seconds after open and both bids 5 seconds before close. No additional fees. Blank quote returns failed a check. Neither column represents broker fills.')
        try:
            closing_rows = close_table(root,database_path)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, ZeroDivisionError):
            st.warning('Could not verify the near-close quote archive.')
        else:
            if closing_rows:
                st.dataframe(closing_rows,hide_index=True)
            else:
                st.caption('No completed near-close replays yet.')

    with st.expander('Watchlist news'):
        try:
            stories = latest_news(database_path)
        except (OSError, sqlite3.Error):
            stories = []
            st.warning('The local news archive could not be read.')
        if st.checkbox("Compare one-minute news collection with the paper worker"):
            from analysis.tagged_minute import audit as minute_audit
            try:
                timing = minute_audit(root,database_path,utc_now())
                st.caption(f"{timing['ok']} of {timing['closed']} closed minutes had a complete "
                           f"independent poll. {timing['missing']} had no attempt.")
                st.markdown("**December 29 regular trading hours**")
                if timing["market_minutes"][0]["Elapsed"]:
                    st.table(timing["market_minutes"])
                    st.caption("Completed minutes only. Independent checks use the start minute of a "
                               "successful request. Trader checks use the response minute. A check may "
                               "return no stories. Gaps include any minutes without a logged success.")
                else:
                    st.caption("Coverage starts after the first full trading minute at 9:31 a.m. Eastern.")
                st.markdown("**Article arrivals across the full 24-hour study**")
                st.table([{"Both timely": timing["both"], "Minute only": timing["minute_only"],
                           "Trader only": timing["trader_only"], "Neither timely": timing["neither"],
                           "Pending": timing["pending"], "Conflicting records": timing["conflict"]}])
                if timing["median_lead_seconds"] is not None:
                    st.metric("Median lead when both timely",f"{timing['median_lead_seconds']:+.1f} seconds")
                st.caption("December 29–30 from 07:30 UTC. Timely means first receipt within 15 minutes "
                           "of creation. Only articles observed by at least one collector with a full "
                           "window in the study qualify. Different first versions are excluded. "
                           "Positive lead means the independent collector was faster. Research only.")
            except (OSError,sqlite3.Error,ValueError,TypeError,KeyError):
                st.caption("Independent ticker news comparison unavailable.")
            from analysis.tagged_outcome import report as paired_outcome
            try:
                paired = paired_outcome(root,database_path)
                st.markdown("**December 29 | Which news collector scored higher?**")
                st.caption("First matching timely article per ticker during the regular session. "
                           "Follow the first five-minute move relative to SPY after each receipt. "
                           "Allow one minute, then measure the next 30 minutes in that direction. "
                           "Values are percentage points before costs. Scoring starts at 4:16 p.m. Eastern.")
                if paired["status"]=="partial":
                    st.warning(f"Incomplete minute data for {', '.join(paired['gaps'])}. "
                               f"{len(paired['rows'])} complete comparisons are shown for review only.")
                    if paired["rows"]:
                        st.dataframe(paired["rows"],hide_index=True)
                elif paired["status"] == "scored":
                    st.metric("Minute collector minus trader",f"{paired['mean_pp']:+.3f} pp")
                    order = paired["timing"]
                    st.caption(f"Minute collector first in {order['minute_first']} cases, trader first in "
                               f"{order['trader_first']}, same minute in {order['ties']}.")
                    if order["earlier_pp"] is None:
                        st.info("All receipt minutes matched. There was no timing difference to test.")
                    else:
                        st.caption(f"Across different receipt minutes, the earlier signal averaged "
                                   f"{order['earlier_pp']:+.3f} pp and the later one averaged "
                                   f"{order['later_pp']:+.3f} pp relative to SPY in the predicted direction. "
                                   "These are hypothetical scores before costs.")
                    st.dataframe(paired["rows"],hide_index=True)
                    st.caption("Same-minute receipts use the same prices. This single session cannot establish an edge.")
                else:
                    st.caption(paired["status"].capitalize())
            except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
                st.warning("Could not verify matched news results.")
            try:
                from analysis.headline_outcome import report as broad_news
                broad = broad_news(root)
                st.markdown("**December 29 | Company names beyond ticker tags**")
                st.caption(f"{broad['minutes']} of 390 session minutes sampled. "
                           f"{broad['no_overlap']} checks had no overlap with prior stories. "
                           f"{broad['eligible']} qualifying company and tag combinations.")
                st.caption("Outside means no watchlist tag. Direct means the company itself was tagged. "
                           "Each group uses its first timely single-company mention per stock. "
                           "Positive scores mean the first five-minute move versus SPY continued "
                           "over 30 minutes after a one-minute delay. Before costs, research only.")
                if broad["status"] in ("scored","incomplete prices"):
                    if any(r["Incomplete"] for r in broad["summary"]):
                        st.warning("Missing prices after 4:46 p.m. Eastern. Averages exclude incomplete "
                                   "observations. Missing minutes are listed by ticker below.")
                    st.table(broad["summary"])
                    st.dataframe(broad["rows"],hide_index=True)
                else:
                    st.caption("Scoring starts at 4:16 p.m. Eastern." if broad["status"]=="pending"
                               else broad["status"].capitalize())
            except (OSError,sqlite3.Error,ValueError,TypeError,KeyError,AttributeError):
                st.caption("Company mention study unavailable.")
        if st.button('Check ticker news delays',key='news_latency_check'):
            from .news_latency import audit
            try:
                result = audit(root,database_path)
                st.session_state['news_latency'] = (str(database_path),utc_now().isoformat(),result)
            except (OSError,sqlite3.Error,ValueError):
                st.session_state.pop('news_latency',None)
                st.warning('Could not match local news and worker logs.')
        latency = st.session_state.get('news_latency')
        if latency and latency[0]==str(database_path):
            if latency[2]:
                st.caption('Ticker news timing checked '+local_time(latency[1])+'. Timely means received within 15 minutes of the publisher timestamp.')
                st.dataframe([{'Time since prior successful poll':label,'First reports':r['total'],
                               'Timely':r['timely'],'Late':r['late'],'Invalid times':r['invalid'],
                               'Late and created during long gap':r['inside_gap']}
                              for label,r in latency[2].items()],hide_index=True)
                st.caption('Only single-page receipts matching local counts are grouped. Missing logs and changes to the watchlist can affect the result. A gap cannot establish when a vendor made an article available.')
            else:
                st.caption('No ticker news archive available.')
        if (cycle.get('tagged_news') or {}).get('status') == 'unavailable':
            st.warning('The latest news refresh failed. Earlier records may still be available.')
        if (cycle.get('tagged_news') or {}).get('coverage') in ('page_limit','repeated_token','fetch_failed'):
            st.warning('News coverage is incomplete. Some older stories may be missing.')
        if (cycle.get('tagged_news') or {}).get('local_errors'):
            st.warning('A local research source failed during the last cycle. Coverage may be incomplete.')
        try:
            study = scorecard(Path(project_root), database_path)
        except (OSError, ValueError, KeyError, sqlite3.Error):
            study = []
            st.warning('The headline study could not be read.')
        if study:
            st.caption('One-session headline study · Excess versus SPY after modeled stock costs. Results are preliminary and share trading dates.')
            st.caption('Rating changes use the first qualifying rating per issuer and session. The same story can also enter the issuer study. Downgrades show long stock returns.')
            st.caption('Price targets use the first change per issuer and session. Delayed means over 15 minutes through six hours. Cuts also show long stock returns.')
            st.caption('Annual guidance is inferred from headlines. Repeated same-direction reports within seven days are suppressed. A report can describe an older event.')
            st.caption('Scored days count distinct sessions with prices. Daily mean weights each such day equally. Pending excludes failed price lookups awaiting retry.')
            st.caption('Sector gap compares the same stock return with a sector ETF. Only covered stocks with both prices enter the sector average.')
            st.caption('Partial days have some prices missing. Complete-day mean includes only sessions with every stock in that group priced against SPY. Missing prices may bias either estimate.')
            def study_label(cohort):
                if cohort == 'Reported official stock purchase':
                    return 'Purchase news'
                if cohort == 'NASA named recipient':
                    return 'NASA award research'
                if cohort.startswith('DOE '):
                    return 'DOE financing pilot'
                if cohort in ('SEC 13D', 'SEC 13G'):
                    return 'SEC ownership'
                if cohort.startswith('support '):
                    return 'Reported official support'
                if cohort.startswith('guidance '):
                    return 'Annual guidance'
                if cohort.startswith('target '):
                    return 'Price targets'
                return 'Ratings' if cohort in ('upgrade','downgrade') else 'Issuer news'
            st.dataframe([{'Study':study_label(r['cohort']),
                           'Group':r['cohort'], 'Recorded':r['calls'], 'Scored':r['scored'],
                           'Pending':r['calls']-r['scored']-r['retries'], 'Retry':r['retries'],
                           'Scored days':r['scored_days'], 'Beat SPY':r['wins'] if r['scored'] else None,
                           'Partial days':r['partial_days'], 'Complete days':r['complete_days'],
                           'Complete-day mean':f"{r['complete_excess']*100:+.2f} pp" if r['complete_days'] else 'Pending',
                           'Sector pairs':r['sector_n'],
                           'Sector gap':f"{r['sector_mean']*100:+.2f} pp" if r['sector_n'] else 'N/A',
                           'Daily mean':f"{r['daily_excess']*100:+.2f} pp" if r['scored'] else 'Pending',
                           'Mean excess':f"{r['mean_excess']*100:+.2f} pp" if r['scored'] else 'Pending'}
                          for r in study],hide_index=True)
        if stories:
            st.caption('Latest 25 locally observed stories. Provider tags indicate mentions. Times are shown in US Central time. No orders are generated.')
            st.dataframe([{'Symbols':r['symbols'],'Headline':r['title'],'Source':r['source'],
                           'Created':local_time(r['created']),'Observed':local_time(r['observed']),
                           'Link':r['url']} for r in stories],hide_index=True,
                         column_config={'Link':st.column_config.LinkColumn(display_text='Open')})
        else:
            st.caption('No ticker-tagged stories available yet.')

    positions=[]
    for leg,book in report['books'].items():
        for symbol,quantity in book['positions'].items():
            positions.append({'Allocation':'Momentum' if leg=='strategy' else 'SPY control','Asset':symbol,'Quantity':quantity})
    st.subheader('Positions and orders')
    if positions:
        st.dataframe(positions,hide_index=True,column_config={'Quantity':st.column_config.NumberColumn(format='%.9f')})
    else:
        st.caption('No trial positions are held.')
    visible_orders=[{'Allocation':'Momentum' if row['leg']=='strategy' else 'SPY control',
                    'Session':row['execution_session'],'Asset':row['symbol'],'Side':row['side'].capitalize(),
                    'Status':row['status'].replace('_',' '),'Requested ($)':row['notional'],
                    'Filled quantity':row['filled_qty'],'Average fill ($)':row['filled_avg_price']}
                   for row in reversed(snapshot['orders'])]
    if visible_orders:
        st.dataframe(visible_orders,hide_index=True,column_config={
            'Requested ($)':st.column_config.NumberColumn(format='$%.2f'),
            'Filled quantity':st.column_config.NumberColumn(format='%.9f'),
            'Average fill ($)':st.column_config.NumberColumn(format='$%.4f')})
    else:
        st.caption('No trial orders have been sent. The preview does not place an order.')
    comparisons = [{'Session':r['execution_session'],'Asset':r['symbol'],'Side':r['side'],
                    'Feed':q['feed'],'Quote age (s)':round(q['age'],2),'Bid':q['bid'],'Ask':q['ask'],
                    'vs midpoint (bp)':round(q['mid_bps'],2),'vs bid/ask (bp)':round(q['touch_bps'],2)}
                   for r in reversed(snapshot['orders']) if (q:=r.get('fill_comparison'))]
    costs = execution_costs(snapshot['orders'],report['books'])
    with st.expander("DBC vs SPY · Compare four risk forecasts"):
        from analysis.relative_risk_forward import review as compare_risk
        st.caption("December 29 through January 28. Probability of a return gap of at least one percentage point in either direction, from 9:35 a.m. to ten minutes before close Eastern. Lower mean squared error is better.")
        try:
            comparison = compare_risk(Path(project_root))
            st.caption(f"{comparison['scored']} scored · {comparison['pending']} awaiting results · {comparison['missed']} missed forecasts")
            if comparison["rows"]:
                st.write("Latest forecast for "+comparison["latest"])
                st.dataframe(comparison["rows"],hide_index=True,width="stretch")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.caption("Verified model comparison unavailable.")
    with st.expander("December 29 · DBC vs SPY risk forecast"):
        from analysis.spy_early_risk import report as early_risk
        st.caption("Chance that returns differ by at least one percentage point in either direction from 9:35 a.m. to 3:50 p.m. Eastern. Adjusted minute prices exclude execution costs.")
        try:
            risk = early_risk(Path(project_root),utc_now())
            left,right = st.columns(2)
            left.metric("With early SPY move",f"{risk['p']:.1%}")
            right.metric("Historical baseline",f"{risk['baseline']:.1%}")
            if risk["status"]=="measured":
                st.write(f"DBC minus SPY was {risk['gap']:+.3f} pp. Threshold {'reached' if risk['event'] else 'not reached'}.")
                st.caption(f"Squared probability error was {risk['model_error']:.4f} for the model and {risk['baseline_error']:.4f} for the baseline. Lower is better. One session cannot establish accuracy.")
            else:
                st.caption("Scoring starts after 4:07 p.m. Eastern on December 29, 2026. Status is "+risk["status"]+".")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.caption("Verified forecast or measurement unavailable.")
    with st.expander("December 30 and 31 | Independent closing estimates"):
        from analysis.paired_closes import report as paired_closes
        st.caption("Cumulative returns from the December 29 paper fills, using consolidated quote midpoints five seconds before close. Includes modeled entry costs. Excludes dividends and liquidation costs. These estimates cannot verify continuous stop monitoring or replace ledger marks.")
        try:
            estimates = paired_closes(Path(project_root),snapshot)
            if estimates:
                st.dataframe(estimates,hide_index=True)
            else:
                st.caption("No verified paired estimates available.")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.warning("Could not verify the closing estimates.")
    with st.expander("First 21 sessions · DBC vs SPY"):
        from analysis.trial_first_close import reference
        st.caption("December 29 to January 28 · Momentum selected DBC. Requiring stronger overnight and regular-session returns selected SPY. This reuses the two paper allocations.")
        try:
            rotation = reference(Path(project_root),snapshot,utc_now(),rotation=True)
            if rotation["status"]=="measured":
                extra = rotation["distributions"]
                left,right = st.columns(2)
                left.metric("DBC minus SPY · Price",f"{rotation['gap_pp']:+.3f} pp")
                right.metric("With estimated distributions",f"{extra['gap_pp']:+.3f} pp")
                if extra["gap_pp"]*rotation["gap_pp"]<0:
                    st.warning("Estimated distributions change the leader.")
                st.caption("Ordinary gross distributions held in cash, without reinvestment. Provider records may change. Last checked "+local_time(extra["checked"]))
                st.dataframe(rotation["allocation"]["rows"],hide_index=True,width="stretch")
                st.caption("Actual opening quantities and remaining cash, modeled entry costs and consolidated midpoints five seconds before close. Price returns exclude distributions and exit costs.")
                if rotation["partial_legs"]:
                    st.warning("Partial opening fills affected the comparison.")
            else:
                st.caption(rotation["status"])
        except (OSError,ValueError,KeyError,TypeError):
            st.warning("Unable to verify the 21-session paper comparison.")
    with st.expander("QQQ, DBC and SPY at the first paper fill"):
        from analysis.trial_first_close import reference, selector_quotes
        st.caption("Quote replay from just before the earlier Dec 29 paper fill. Buy at the ask and sell at the bid five seconds before close on Dec 29 or Jan 28. Includes 0.10% per fill. Excludes distributions and splits. These are simulated prices.")
        try:
            now = utc_now()
            aligned = selector_quotes(Path(project_root),snapshot,reference(Path(project_root),snapshot,now),now)
            if aligned:
                st.dataframe(aligned,hide_index=True,width="stretch")
            else:
                st.caption("Requires two complete Dec 29 fills and verified quotes after the close.")
        except (OSError,ValueError,KeyError,TypeError,ArithmeticError):
            st.warning("Unable to verify the three-fund quote replay.")
    with st.expander("First session near close · Strategy vs SPY"):
        from analysis.trial_first_close import reference, attribution
        st.caption("Separate estimate using paired opening fills, remaining cash and modeled entry costs. Delayed consolidated midpoints five seconds before the scheduled close. No exit assumed.")
        try:
            estimate = reference(Path(project_root),snapshot,utc_now())
            if estimate["status"]=="measured":
                a,b,c = st.columns(3)
                a.metric("Strategy",f"${estimate['equity']['strategy']:.2f}")
                b.metric("SPY",f"${estimate['equity']['control']:.2f}")
                c.metric("Difference",f"{estimate['gap_pp']:+.3f} pp")
                if estimate["partial_legs"]:
                    st.caption("Partial fills with unspent cash included · "+", ".join(estimate["partial_legs"]))
                allocation = estimate["allocation"]
                st.dataframe(allocation["rows"],hide_index=True,width="stretch")
                st.caption(f"Unspent cash changed the gap by {allocation['change']:+.4f} pp. "
                           f"Fully invested gap at the same average fill prices and proportional costs would be {allocation['full_gap']:+.4f} pp. "
                           "Larger fills might have received different prices.")
                if allocation["reversal"]:
                    st.warning("Unspent cash changed which allocation led. The paper score uses actual filled quantities.")
                st.caption("Reference time "+estimate["at"])
                if not estimate["partial_legs"]:
                    try:
                        breakdown = attribution(Path(project_root),snapshot,estimate,utc_now())
                        if breakdown:
                            st.dataframe(breakdown,hide_index=True,width="stretch")
                            if any(r["Component"]=="Entry timing" for r in breakdown):
                                st.caption("Market movement starts at the earlier order completion for both legs. Entry timing shows the effect of waiting for each completion at the actual filled quantity.")
                            else:
                                st.caption("No shared entry quote yet. Market movement starts at each order's own completion midpoint.")
                            st.caption("The fill comparison includes price changes during execution.")
                        else:
                            st.caption("Breakdown requires both verified completion quotes.")
                    except (OSError,ValueError,TypeError,KeyError):
                        st.warning("Could not reconcile the first-session breakdown.")
            else:
                st.caption(estimate["status"].capitalize())
        except (OSError,ValueError,TypeError,KeyError):
            st.warning("First-session estimate could not be verified.")
    if any(row['filled'] for row in costs.values()):
        with st.expander("Completed paper orders versus consolidated quotes"):
            from .trial_fill_sip import compare as compare_fills
            st.caption("Average simulated fill versus the last eligible SIP quote before completion. "
                       "Positive values mean worse prices. Buys use the ask and sales use the bid. "
                       "Available after 16 minutes. Partial orders are excluded. Multiple fills can span different prices.")
            try:
                completed = compare_fills(Path(project_root),snapshot,utc_now())
                if completed:
                    st.dataframe(completed,hide_index=True)
                else:
                    st.caption("Awaiting completed orders.")
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                st.warning("Could not verify the consolidated quote comparison.")
        with st.expander('Paper fills versus pre-order quotes'):
            st.caption("DBC and SPY entry replay, December 14–22, 2026. IEX and consolidated SIP "
                       "quotes both passed in 4,097 of 4,200 sampled seconds. The absolute difference "
                       "between feeds in relative ask prices was 6.85 basis points at the "
                       "95th percentile. This measures historical quote variation only.")
            st.caption('Each order counts once at its cumulative filled quantity. The midpoint gap measures the extra cost of paper fills at those quantities. The trial also deducts the modeled charge. Missing quotes leave the gap blank.')
            st.dataframe([{'Allocation':leg.title(),
                           'Orders with quotes':f"{row['covered']}/{row['filled']}",
                           'Midpoint gap ($)':row['midpoint_gap'],
                           'Value-weighted gap (bp)':row['weighted_bps'],
                           'Modeled charge ($)':row['modeled_cost']}
                          for leg,row in costs.items()], hide_index=True)
            if all(row['midpoint_gap'] is not None for row in costs.values()):
                difference = costs['strategy']['midpoint_gap']-costs['control']['midpoint_gap']
                st.caption(f'Strategy minus benchmark midpoint cost is {difference:+.4f} USD before modeled charges. Positive means execution reduced the strategy lead.')
            parts = gap_attribution(report['excess_return'], plan['initial_cash_each_leg'], costs)
            if parts is not None:
                st.markdown("**What explains the return gap versus SPY?**")
                st.table([{"Component": label, "Percentage points": f"{100*value:+.4f}"}
                          for label, value in (
                              ("At pre-order midpoints", parts["midpoint"]),
                              ("Paper fills relative to midpoints", parts["execution"]),
                              ("Modeled charges", parts["charges"]),
                              ("Net gap versus SPY", report["excess_return"]))])
                st.caption("The first three rows add to the net gap before rounding. Positive values "
                           "favor the strategy. The midpoint estimate holds quantities and timing fixed. "
                           "It includes market moves between orders and assumes midpoint execution.")
            if comparisons:
                st.caption('Positive values mean a worse average fill. Buys use the ask and sales use the bid. Prices can move between quote and fill. Modeled costs are excluded.')
                st.dataframe(comparisons,hide_index=True)
    with st.expander('Trial controls and limits'):
        st.write(f"Initial virtual capital: ${plan['initial_cash_each_leg']} per allocation. Strategy loss stop: ${plan['strategy_loss_stop_dollars']}. Evaluation horizon: {plan['evaluation_sessions']} completed sessions.")
        st.caption('The worker processes stop requests. If the worker is offline, positions remain open until it runs again.')
        with st.form('trial_stop_form'):
            confirm=st.checkbox('Request cancellation of pending buys and closure of this trial’s paper positions',key='trial_stop_confirmation',disabled=report['status']!='armed')
            # Form widgets submit together; validate the checkbox on the server.
            submitted=st.form_submit_button('Request trial stop',icon=':material/stop_circle:',disabled=report['status']!='armed')
            if submitted:
                if not confirm:
                    st.error('Select the confirmation checkbox before requesting a stop.')
                elif request_trial_stop(Database(Path(database_path)),trial_id,'dashboard_stop_request'):
                    load_trial.clear(); st.rerun()
        st.download_button('Download trial snapshot',data=json.dumps({'report':report,'signal':signal},indent=2),
                           file_name='paper-trial-snapshot.json',mime='application/json',icon=':material/download:')


@st.cache_data(ttl=300,show_spinner=False)
def event_gate_snapshot(database_path):
    from .config import Settings
    from .event_gates import audit
    settings = Settings.from_env()
    return audit(database_path,settings.auto_categories,settings.auto_min_confidence)


def event_gate_panel(database_path):
    with st.expander('Event pilot | Why signals stop'):
        st.caption('Separate from the momentum trial. Latest event versions assessed by rules v5 through v8, using the dashboard configuration. Refreshes every five minutes.')
        try:
            report = event_gate_snapshot(str(database_path))
        except (ValueError, KeyError, OSError, sqlite3.Error):
            st.caption('Event history unavailable.')
            return
        counts = report['counts']
        if not counts['assessments']:
            st.caption('No matching assessments yet.')
            return
        st.write(f"{counts['category']:,} of {counts['assessments']:,} assessments matched enabled categories. "
                 f"{counts['potential_confidence']:,} could reach the {report['threshold']:.3f} cutoff before other checks.")
        if counts['category']:
            st.caption(f"Highest potential score {report['highest_potential']:.4f}. This score is not a probability. "
                       f"Removing the estimated delay penalty would put {report['no_delay_estimate']} at or above the cutoff. Other checks still apply.")
            sources = report.get('providers', {})
            if sources:
                st.write("Where each source loses candidates")
                st.dataframe([{"Source":name, "Enabled":r["assessed"], "Late":r["late"],
                               "Time unverified":r["missing_time"], "Timely":r["timely"],
                               "Confirmed":r["confirmed"], "Novel":r["novel"],
                               "Quality checks passed":r["initial_pass"],
                               "Directional":r["directional"], "Met cutoff":r["eligible"]}
                              for name,r in sorted(sources.items(),key=lambda item:-item[1]["assessed"])],
                             hide_index=True)
                st.caption("Late and unverified times are excluded from Timely. From Timely onward, "
                           "each column counts assessments that passed all preceding checks. "
                           "Quality checks include impact, security mapping and quote requirements. "
                           "The cutoff applies last here to show whether changing it alone would help.")
            if report.get("arrival"):
                st.write("When late reports first reached the system")
                st.dataframe([{"Source":name, "Stale":r["late"], "Early first version":r["early_receipt"],
                               "Before poll history":r["before_history"], "No timely poll":r["no_poll"],
                               "Timely poll":r["prior_poll"], "Unclear timing":r["unknown"],
                               "Via backup RSS":r["rss"]}
                              for name,r in sorted(report["arrival"].items(),key=lambda item:-item[1]["late"])],
                             hide_index=True)
                st.caption("Timing uses the latest publication timestamp and the age limit recorded at assessment. "
                           "A timely poll started and finished successfully within that window. It may have used "
                           "a different query. An early first version may lack later details. Backup RSS overlaps "
                           "the timing columns. These counts cannot establish when an article was available.")
            if report['timing']:
                st.caption('Cases that cross the score threshold only after removing the delay penalty. First sighting may be a listing. Later versions may contain new facts. Earlier successful polls cannot establish when an article became available.')
                st.dataframe([{'Source':r['provider'],'First seen (UTC)':r['first'],
                               'Publication to first (min)':r['before_minutes'],
                               'First to latest (min)':r['later_minutes'],
                               'Prior successful polls':r['polls'],
                               'Meets score at first sighting*':r['meets_at_first']}
                              for r in report['timing']],hide_index=True)
                st.caption('*Hypothetical score using the latest content at first sighting. No earlier trade is assumed.')
            flags = report['category_flags']
            if flags:
                st.dataframe([{'Reason':key,'Assessments':n} for key,n in sorted(flags.items(),key=lambda pair:-pair[1])],
                             hide_index=True)
                st.caption('Reasons overlap across enabled categories. These historical counts do not indicate open orders.')


@st.fragment(run_every=300)
def credit_panel(project_root):
    with st.expander("Credit rule replication | Dec 29 to Mar 31"):
        st.caption("Separate simulation overlapping the first commodity study. No orders. Both cost levels must beat SPY and rotation, with every input on time.")
        try:
            from analysis.credit_replication import refresh
            data = refresh(Path(project_root))
            st.write(f"Initial credit pick {data['initial']} | Rotation {data['rotation']} | {data['completed']} of 63 sessions")
            if data["late"]:
                st.warning("Timing requirement failed for " + ", ".join(data["late"]))
            if data["scores"]:
                st.caption("Cumulative simulated returns through " + data["through"])
                st.dataframe([{"Cost per fill": f"{fee} bp", "Credit rule": f"{v['challenger']:+.2%}",
                               "Rotation": f"{v['rotation']:+.2%}", "SPY": f"{v['spy']:+.2%}",
                               "Gap vs SPY (pp)": round(100*(v["challenger"]-v["spy"]),3)}
                              for fee,v in data["scores"].items()], hide_index=True)
            if data["passed"] is not None:
                st.write("All criteria met." if data["passed"] else "Study criteria not met.")
        except (ImportError, OSError, TypeError, KeyError, ValueError, ArithmeticError):
            st.caption("Verified replication records unavailable.")


def render(database_path: Path, project_root: Path):
    st.title('Paper trial')
    st.caption('Fixed momentum strategy compared with a SPY control · $100 virtual capital per allocation · Paper only')
    Database(database_path).initialize()
    trial_panel(str(database_path),str(project_root),'momentum-forward-paper-v1')
    from .dbc_range_report import render_range
    render_range(Path(project_root))
    commodity_panel(project_root)
    credit_panel(project_root)
    event_gate_panel(database_path)
    from .world_news_report import render_pairs
    render_pairs(Path(project_root), database_path)


def render_qqq(root, snapshot):
    from .trial_qqq import series
    from .timeutils import utc_now
    st.caption("Starts at the first shared paper valuation. Each day uses the last recorded "
               "valuation after the session is over. QQQ uses historical SIP midpoints without "
               "fees, dividends or split adjustments. It is a price reference only. "
               "The SPY paper account remains the primary comparison.")
    try:
        points, missing = series(root, snapshot, utc_now())
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        st.warning("Unable to verify the QQQ comparison.")
        return
    if missing:
        st.caption(f"{missing} reference points unavailable. Missing prices are never substituted.")
    if len(points) < 2:
        st.info("Waiting for the first shared valuation and a later session mark. Updates after 4:16 p.m. Eastern.")
        return
    latest = points[-1]
    st.caption("From "+local_time(points[0]["time"])+" through "+local_time(latest["time"]))
    left, right = st.columns(2)
    for column, symbol in ((left,"SPY"),(right,"QQQ")):
        column.metric("Momentum vs "+symbol, f"{latest['Momentum']-latest[symbol]:+.2f} pp")
    frame = pd.DataFrame(points)
    frame["Time"] = pd.to_datetime(frame["time"],utc=True).dt.tz_convert(LOCAL)
    st.line_chart(frame,x="Time",y=["Momentum","SPY","QQQ"],y_label="Return (%)",height=260)

def show_horizon(root,plan_hash):
    import json
    from .strategy_experiment import digest
    try:
        data = json.loads((root/"analysis/trial_horizon.json").read_bytes())
        if digest(data)!="479a0b94736d9d13922ad50df39fe3245cec9e57f82c685bd1d17611ae29dfe5" or data["plan"]!=plan_hash:
            raise ValueError("Replay mismatch")
    except (OSError,ValueError,TypeError):
        st.caption("Historical comparison unavailable for this trial plan.")
        return
    recent = data["rows"][2]
    st.caption(f"Historical 63-session replay · July 2017 to December 2026. Momentum beat SPY in {recent['win_rate']}% of overlapping periods. Median gap {recent['median_pp']:+.2f} percentage points.")
    with st.expander("Historical results against SPY and QQQ"):
        st.dataframe([{"History":r["start"]+" to "+r["end"],"Fund":r["benchmark"],
                       "Rolling periods":r["windows"],"Win %":r["win_rate"],
                       "Win % by start":f"{r['low']:.1f}–{r['high']:.1f}",
                       "Median gap (pp)":r["median_pp"],"Worst (pp)":r["worst_pp"],"Best (pp)":r["best_pp"]}
                      for r in data["rows"]],hide_index=True)
        st.caption("Each period starts at the next open and ends at the 63rd close. Gaps compare momentum with holding the named fund. Both pay 0.10% per fill. Ties count as zero wins.")
        st.caption("The range uses 63 different start offsets, taking consecutive nonoverlapping periods within each offset. Offsets share data. Historical rates cannot predict the odds of winning this paper trial. Adjusted bars omit intraday stops, spreads and order rejections.")
