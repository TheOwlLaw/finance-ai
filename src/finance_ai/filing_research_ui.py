"""Local-only browsing of captured filing evidence."""
from __future__ import annotations

import json
from pathlib import Path
import streamlit as st

from .filing_exhibits import annual_guidance_ranges
from .filing_research import read_filing_research


@st.cache_data(ttl=15)
def snapshot(path: str):
    return read_filing_research(Path(path))


def render(database_path: Path):
    st.title('Corporate filing research')
    st.caption('SEC 8-K documents and declared item categories. Research flags are not buy/sell predictions.')
    if st.button('Refresh filings'):
        snapshot.clear()
    guidance = Path(__file__).resolve().parents[2]/"research_runs/sec-guidance-forward-v1"
    if (guidance/"calendar.json").exists():
        with st.expander("Guidance changes vs SPY"):
            from analysis.sec_guidance_forward import review, load, utc_now
            st.caption("21-session study · Evidence cutoff 9:25 am Eastern. Entry at 9:37 am. Both groups simulate buying the stock through five seconds before close.")
            try:
                days = load(guidance/"calendar.json")["days"]
                sessions, observations = review(guidance,days,utc_now())
                a,b,c = st.columns(3)
                a.metric("Registered sessions",sum(r["Signals"] is not None for r in sessions))
                b.metric("Missed windows",sum(r["Status"]=="Missed" for r in sessions))
                c.metric("Measured signals",sum(r["Gross vs SPY (pp)"] is not None for r in observations))
                if observations:
                    st.dataframe(observations,hide_index=True,width="stretch")
                st.dataframe(sessions,hide_index=True,width="stretch")
                st.caption("Gross uses quote midpoints. Long returns include the spread and 10 basis points per fill. A negative result on lowered guidance is not a short-sale profit.")
            except (ValueError,TypeError,KeyError,OSError):
                st.warning("Could not verify guidance study records.")
    extra = Path(__file__).resolve().parents[2]/"research_runs/sec-earnings-discovery-v1/filings.sqlite3"
    if extra.exists():
        with st.expander("Earnings filings beyond the watchlist"):
            st.caption("SEC Item 2.02 · Historical filings can arrive late. Outlook wording describes management guidance and does not predict returns.")
            try:
                records = snapshot(str(extra))["documents"]
                st.dataframe([{"Ticker":r["symbol"],"Filed":r["filed_on"],
                               "Document received (UTC)":r["content_observed_at"][:19],
                               "Exhibits":len(r["exhibits"]),
                               "Outlook":r["guidance_summary"]["captured_wording"],
                               "SEC":r["document_url"]} for r in records],
                             column_config={"SEC":st.column_config.LinkColumn("SEC",display_text="Filing")},
                             hide_index=True,width="stretch")
                for r in records:
                    for exhibit in r["exhibits"]:
                        if exhibit["guidance_statements"]:
                            st.link_button(f"{r['symbol']} · Open guidance exhibit",exhibit["document_url"])
                            st.caption("Exhibit received (UTC) "+exhibit["content_observed_at"][:19])
            except (KeyError, ValueError, OSError):
                st.warning("Additional filing evidence unavailable.")
    data = snapshot(str(database_path))
    run = data['latest_run']
    if run:
        a, b, c = st.columns(3)
        a.metric('Captured documents', len(data['documents']))
        b.metric('Issuer coverage, latest scan', f"{run['issuers_ok']}/{run['issuers']}")
        c.metric('Pending backfill, latest scan', run['deferred'])
        st.caption(f"Last scan: {run['completed_at']} · {run['status']}")
        if run['errors']:
            st.warning('Some sources or documents failed. Missing evidence is not an absence of company news.')
            st.dataframe(run['errors'], hide_index=True, width='stretch')
    if not data['documents']:
        st.info('No filing documents captured yet. Run `python -m finance_ai.cli filings-scan`, or keep `filings-watch` running.')
        return
    st.info('Content observed at is our first saved retrieval time. Filing date and reported acceptance time do not establish first public availability. Selected same-filing exhibits have their own capture times.')
    if run:
        st.caption(f"Exhibits, latest scan: {run.get('exhibits_captured', 0)} new · {run.get('exhibits_already_captured', 0)} already captured · {run.get('exhibits_deferred', 0)} pending · {run.get('exhibits_excluded_by_limit', 0)} excluded by per-filing cap")
    rows = data['documents']
    symbols = st.multiselect('Companies', sorted({row['symbol'] for row in rows}))
    features = st.multiselect('Filing categories', sorted({feature for row in rows for feature in row['features']}))
    rows = [row for row in rows if (not symbols or row['symbol'] in symbols)
            and (not features or set(features).intersection(row['features']))]
    st.dataframe([{'Company': row['symbol'], 'Form': row['form'], 'Filed': row['filed_on'],
                   'Categories': ', '.join(row['features']), 'Content observed at': row['content_observed_at'],
                   'Accession': row['accession']} for row in rows], hide_index=True, width='stretch')
    if rows:
        chosen = st.selectbox('Read captured document', rows,
                              format_func=lambda row: f"{row['symbol']} · {row['filed_on']} · {row['accession']}")
        st.link_button('Open original SEC filing', chosen['document_url'])
        st.caption(f"Reported acceptance (unverified availability): {chosen['accepted_at_reported']} · SHA-256: {chosen['content_hash']}")
        if chosen['form'].endswith('/A'):
            st.warning('This is an amendment, kept under its own accession. It is not a second original event.')
        if chosen['text_truncated']:
            st.caption('The searchable text was truncated at the configured limit; the complete response is archived locally.')
        st.text_area('Captured text', chosen['text_content'], height=360, disabled=True)
        exhibits = chosen.get('exhibits', [])
        if exhibits:
            st.subheader('Supporting exhibits')
            summary = chosen['guidance_summary']
            st.caption(f"Captured guidance wording: {summary['captured_wording']} · {summary['statement_matches']} matches in {summary['supporting_exhibits']} exhibits. Repeated wording belongs to one filing event, not independent signals.")
            exhibit = st.selectbox('Read supporting exhibit', exhibits, format_func=lambda row: row['label'])
            st.link_button('Open original SEC exhibit', exhibit['document_url'])
            st.caption(f"Content observed at: {exhibit['content_observed_at']} · SHA-256: {exhibit['content_hash']}")
            st.text_area('Captured exhibit text', exhibit['text_content'], height=360, disabled=True)
            if exhibit['text_truncated']:
                st.caption('Exhibit text and feature extraction were truncated at the configured limit. The full response is archived locally.')
            st.caption(f"Statement parser: {exhibit['parser_version']}. Matches describe document wording, not verified surprises or price predictions.")
            ranges = annual_guidance_ranges(exhibit['text_content'])
            if ranges:
                st.subheader('Full-year guidance ranges')
                st.caption('Calculated from the selected exhibit on review. Midpoints are arithmetic averages. No analyst consensus or prior outlook is compared.')
                st.dataframe([{'Year': str(r['year']), 'Metric': r['metric'], 'Unit': r['unit'],
                               'Low': r['low'], 'Midpoint': r['midpoint'], 'High': r['high'],
                               'Source wording': r['evidence']} for r in ranges], hide_index=True, width='stretch')
            claims = exhibit['guidance_statements']
            if claims:
                st.dataframe([{'Statement direction': row['statement_direction'], 'Source wording': row['evidence']}
                              for row in claims], hide_index=True, width='stretch')
            else:
                st.caption('No explicit guidance-revision grammar matched. Numeric outlook tables and implicit comparisons are not interpreted.')
        else:
            st.caption('No supporting exhibit has been captured for this filing. This does not prove that no exhibit exists.')
        st.download_button('Download captured evidence', json.dumps(chosen, indent=2),
                           file_name=f"{chosen['accession']}.json", mime='application/json')
