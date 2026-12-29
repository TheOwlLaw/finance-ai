"""Prospective SEC outlook comparison. No orders or short positions."""
from pathlib import Path
from datetime import timedelta
from time import sleep
import hashlib
import sys
import re
from finance_ai.filing_exhibits import guidance_statements, LEGACY_CLAIM_VERSION, SUPPORTED_CLAIM_VERSIONS

from analysis.sec_earnings_discovery import ROOT as EXTRA
from analysis.late_purchase_quotes import clients, digest, latest, load, publish, replay
from finance_ai.config import Settings
from finance_ai.filing_research import FilingText, read_filing_research
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp, utc_now

ROOT = Path("research_runs/sec-guidance-forward-v1")
FIRST = "2026-12-29"
LAST = "2027-01-28"
MIN = timedelta(minutes=1)


RULE = "issuer-context-v1"
AMBIGUOUS = re.compile(
    r"\b(?:analysts?|competitors?|peers?|economists?|brokers?|consensus|third[- ]party|"
    r"den(?:y|ies|ied|ial)|disputes?|disputed|rumou?rs?|incorrectly|falsely|"
    r"previously|earlier|historically|prior|last (?:year|quarter|month)|"
    r"(?:previous|preceding) (?:year|quarter|month)|[a-z]+n't|without|"
    r"neither|nor|untrue|false|retracted|withdrawn|rescinded)\b|\?",re.I)


def issuer_claims(text):
    """Recheck original plaintext without mutating archived extraction results."""
    for claim in guidance_statements(text):
        start,end = claim["match_start"],claim["match_end"]
        left = max(text.rfind(mark,0,start) for mark in ("\n",". ","! ","? "))+1
        right = re.search(r"\n|[.!?](?=\s|$)",text[end:end+300])
        context = text[max(left,start-300):end+(right.end() if right else 300)]
        if not AMBIGUOUS.search(context.replace("\u2019","'")):
            yield claim


def archived_bytes(row):
    payload = Path(row["raw_path"]).read_bytes()
    if hashlib.sha256(payload).hexdigest() != row["content_hash"]:
        raise ValueError("SEC archive hash mismatch")
    return payload


def verify_exhibit(ex):
    version = ex["parser_version"]
    if version not in SUPPORTED_CLAIM_VERSIONS:
        raise ValueError("Unknown SEC exhibit parser")
    parser = FilingText()
    parser.feed(archived_bytes(ex).decode("utf-8", errors="replace"))
    parser.close()
    if parser.text(preserve_blocks=version != LEGACY_CLAIM_VERSION) != ex["text_content"]:
        raise ValueError("SEC exhibit text mismatch")


def select(documents, previous, day, *, verify=True):
    lower = stamp(previous,"open")-5*MIN
    upper = stamp(day,"open")-5*MIN
    groups = {}
    for doc in documents:
        if (doc["form"]!="8-K" or "2.02" not in doc["items"] or doc["symbol"]=="SPY"
                or not previous["date"]<=doc["filed_on"]<=day["date"]
                or parse_timestamp(doc["content_observed_at"])>upper):
            continue
        checked = False
        for ex in doc["exhibits"]:
            seen = parse_timestamp(ex["content_observed_at"])
            if seen>upper or ex["text_truncated"]:
                continue
            if verify:
                if not checked:
                    archived_bytes(doc)
                    checked = True
                verify_exhibit(ex)
            for claim in issuer_claims(ex["text_content"]):
                key = doc["symbol"]
                groups.setdefault(key,[]).append((seen,doc["accession"],ex["content_hash"],
                                                 claim["statement_direction"]))
    selected = {}
    for symbol,items in sorted(groups.items()):
        directions = {i[3] for i in items}
        if len(directions)!=1 or min(i[0] for i in items)<=lower:
            continue
        direction = directions.pop()
        if direction in ("raised","lowered"):
            evidence = sorted({(t.isoformat(),a,h) for t,a,h,_ in items})
            selected[symbol] = dict(direction=direction,evidence=[list(e) for e in evidence])
    return selected


def score(call,raw):
    entry = stamp(call["day"],"open")+7*MIN
    end = stamp(call["day"],"close")-timedelta(seconds=5)
    results = {}
    for s,item in call["signals"].items():
        r = replay([s],entry,end,raw)
        gross = net = None
        if r["entered"] and r["gap_pp"] is not None:
            def mid(key,symbol):
                q = raw[key][symbol]
                return (q["bp"]+q["ap"])/2
            gross = 100*(mid("last",s)/mid("first",s)-mid("last","SPY")/mid("first","SPY"))
            net = r["gap_pp"]
        results[s] = dict(direction=item["direction"],gross_pp=gross,long_net_pp=net,
                          rejected=r["rejected"],exit_issues=r["exit_issues"])
    return results


def cycle(root,calendar,market):
    folder = root/ROOT
    for previous,day in reversed(list(zip(calendar,calendar[1:]))):
        if not FIRST<=day["date"]<=LAST:
            continue
        now = utc_now()
        start = stamp(day,"open")
        end = stamp(day,"close")-timedelta(seconds=5)
        path = folder/(day["date"]+".json")
        out = folder/(day["date"]+"-score.json")
        if not path.exists() and start-5*MIN<=now<start+7*MIN:
            docs = []
            for source in (Settings.from_env(root).database_path,root/EXTRA/"filings.sqlite3"):
                if not source.is_file():
                    raise ValueError("Missing filing ledger")
                docs.extend(read_filing_research(source,None)["documents"])
            signals = select(docs,previous,day)
            at = utc_now()
            if at<start+7*MIN:
                publish(path,dict(day=day,registered=at.isoformat(),signals=signals,rule=RULE))
        if not path.exists() or out.exists() or now<end+17*MIN:
            continue
        call = load(path)
        if call.get("rule")!=RULE or call["day"]!=day or not start-5*MIN<=parse_timestamp(call["registered"])<start+7*MIN:
            raise ValueError("Registration mismatch")
        symbols = sorted(call["signals"])
        raw = dict(first=latest(market,start+7*MIN,symbols),last=latest(market,end,symbols)) if symbols else {}
        publish(out,dict(pin=digest(call),raw=raw,results=score(call,raw),checked=utc_now().isoformat()))


def review(folder, days, now):
    """Replay saved quotes locally and keep missed windows distinct from abstentions."""
    sessions, observations = [], []
    for previous,day in zip(days,days[1:]):
        date = day["date"]
        start = stamp(day,"open")
        due = stamp(day,"close")+17*MIN-timedelta(seconds=5)
        path = folder/(date+".json")
        out = folder/(date+"-score.json")
        if not path.exists():
            if out.exists():
                raise ValueError("Score without registration")
            status = "Missed" if now>=start+7*MIN else "Scheduled" if now<start-5*MIN else "Registering"
            sessions.append(dict(Session=date,Status=status,Signals=None))
            continue
        call = load(path)
        at = parse_timestamp(call["registered"])
        if call.get("rule")!=RULE or call["day"]!=day or at>now or not start-5*MIN<=at<start+7*MIN:
            raise ValueError("Invalid registration time")
        signals = call["signals"]
        for item in signals.values():
            if item["direction"] not in ("raised","lowered") or not item["evidence"]:
                raise ValueError("Missing guidance evidence")
            for seen,_,_ in item["evidence"]:
                if not stamp(previous,"open")-5*MIN<parse_timestamp(seen)<=start-5*MIN:
                    raise ValueError("Evidence outside cutoff")
        results = {}
        status = "Awaiting quotes" if now>=due else "Pending"
        if out.exists():
            saved = load(out)
            if saved["pin"]!=digest(call) or not due<=parse_timestamp(saved["checked"])<=now:
                raise ValueError("Score not linked to timely registration")
            results = score(call,saved["raw"])
            if results!=saved["results"]:
                raise ValueError("Quote replay mismatch")
            status = "Scored" if all(r["gross_pp"] is not None for r in results.values()) else "Incomplete quotes"
        sessions.append(dict(Session=date,Status=status if signals else "No signal",Signals=len(signals)))
        for symbol,item in signals.items():
            row = results.get(symbol,{})
            observations.append({"Session":date,"Ticker":symbol,"Outlook":item["direction"],
                                 "Gross vs SPY (pp)":row.get("gross_pp"),
                                 "Long after costs vs SPY (pp)":row.get("long_net_pp")})
    return sessions,observations


def run(root):
    folder = root/ROOT
    path = folder/"calendar.json"
    broker,market = clients()
    if not path.exists():
        rows = broker.calendar("2026-12-28",LAST)
        if not rows or rows[0]["date"]!="2026-12-28" or rows[-1]["date"]!=LAST:
            raise ValueError("Calendar incomplete")
        publish(path,dict(days=rows,created=utc_now().isoformat()))
    days = load(path)["days"]
    print("Calendar",len(days)-1,"sessions",RULE,flush=True)
    while utc_now()<parse_timestamp("2027-01-30T00:00Z"):
        try:
            cycle(root,days,market)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(120)


if __name__=="__main__":
    run(Path.cwd())
