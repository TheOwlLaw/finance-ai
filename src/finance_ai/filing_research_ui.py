"""Local-only browsing of captured filing evidence."""
from __future__ import annotations

import json
from pathlib import Path
import streamlit as st

from .filing_research import read_filing_research


@st.cache_data(ttl=15)
def snapshot(path: str):
    return read_filing_research(Path(path))


def render(database_path: Path):
    st.title('Corporate filing research')
    st.caption('SEC 8-K documents and declared item categories. Research flags are not buy/sell predictions.')
    if st.button('Refresh filings'):
        snapshot.clear()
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
    st.info('Content observed at is our first saved retrieval time. Filing date and reported acceptance time do not establish first public availability. Exhibits linked from the main filing are not collected yet.')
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
        st.download_button('Download captured evidence', json.dumps(chosen, indent=2),
                           file_name=f"{chosen['accession']}.json", mime='application/json')
