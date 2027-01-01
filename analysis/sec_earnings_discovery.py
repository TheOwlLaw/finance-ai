"""Discover earnings filings in the existing SEC feed, isolated from trading."""
from collections import defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from finance_ai.filing_exhibits import select_exhibit_links
from finance_ai.config import Settings
from finance_ai.filing_research import SecFilingResearch, normalize_cik
from finance_ai.storage import Database
from finance_ai.timeutils import utc_now, isoformat
from datetime import timedelta

ROOT = Path("research_runs/sec-earnings-discovery-v1")


def candidates(records, directory, known, captured=()):
    tickers = defaultdict(set)
    for row in directory.values():
        tickers[normalize_cik(row["cik_str"])].add(row["ticker"])
    found = {}
    for title,summary in records:
        m = re.fullmatch(r"8-K - .+ [(]([0-9]{10})[)] [(]Filer[)]",title)
        if not m or not re.search(r"\bItem 2[.]02:",summary):
            continue
        accession = re.search(r"\b([0-9]{10}-[0-9]{2}-[0-9]{6})\b",summary)
        if accession and accession[1] in captured:
            continue
        cik = m[1]
        if cik in known or len(tickers[cik])!=1:
            continue
        symbol = next(iter(tickers[cik]))
        if re.fullmatch("[A-Z]{1,5}",symbol):
            found[cik] = dict(cik=cik,symbol=symbol)
    return list(found.values())[:20]


def complete_filings(local, limit, since):
    """A later unrelated successful scan cannot close an unfinished filing."""
    saved = defaultdict(set)
    for accession,url in local.execute("SELECT accession,document_url FROM corporate_filing_exhibits"):
        saved[accession].add(url)
    complete = set()
    for accession,url,path,expected in local.execute(
            "SELECT accession,document_url,raw_path,content_hash FROM corporate_filing_documents WHERE filed_on>=?",
            (since,)):
        try:
            raw = Path(path).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=expected:
                continue
            links = select_exhibit_links(raw,url,limit)["selected"]
            if all(link["document_url"] in saved[accession] for link in links):
                complete.add(accession)
        except (OSError,ValueError):
            continue
    return complete


def discover(root):
    settings = Settings.from_env(root)
    policy = json.loads((root/"config/filing_research.json").read_text())
    directory = json.loads((root/"data/sec_company_tickers.json").read_bytes())
    now = utc_now()
    captured = set()
    path = root/ROOT/"filings.sqlite3"
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as local:
            captured = complete_filings(local,policy.get("max_exhibits_per_filing",3),
                                        (now.date()-timedelta(days=14)).isoformat())
    with closing(sqlite3.connect(settings.database_path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT v.title,v.summary FROM events e JOIN event_versions v
            ON v.event_id=e.id AND v.version=e.latest_version WHERE e.provider='SEC'
            AND e.first_retrieved_at BETWEEN ? AND ? AND v.retrieved_at<=?
            ORDER BY e.first_retrieved_at DESC,e.id""",
            (isoformat(now-timedelta(days=14)),isoformat(now),isoformat(now)))
        issuers = candidates(rows,directory,{r["cik"] for r in policy["issuers"]},captured)
    if not issuers:
        return
    folder = root/ROOT
    folder.mkdir(parents=True,exist_ok=True)
    policy.update(issuers=issuers,required_item="2.02",required_form="8-K",lookback_days=14)
    collector = SecFilingResearch(Database(folder/"filings.sqlite3"),folder/"documents",
                                  policy,settings.user_agent)
    result = collector.collect()
    print({k:v for k,v in result.items() if k!="errors"})
    print([(e.get("symbol"),e.get("stage")) for e in result["errors"]])


if __name__=="__main__":
    import sys
    from time import sleep
    from finance_ai.timeutils import parse_timestamp
    if "--watch" not in sys.argv:
        discover(Path.cwd())
    else:
        while utc_now()<parse_timestamp("2027-01-29T00:00Z"):
            try:
                discover(Path.cwd())
                print(utc_now(),"checked",flush=True)
            except Exception as exc:
                print(utc_now(),type(exc).__name__,flush=True)
            sleep(900)
