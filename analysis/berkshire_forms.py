"""Audit Berkshire Form 4 activity across the 2025-26 filing sample."""
from collections import Counter
from pathlib import Path
from time import sleep
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import json
import re

from analysis.form4_recover import fetch, Settings, load, store, sha256

INDEX = Path("research_runs/berkshire-20261220.json")
ROOT = Path("research_runs/berkshire-forms")
OWNER = 1067983


def parse(raw):
    body, = re.findall(rb"<XML>(.*?)</XML>",raw,re.S)
    doc = ElementTree.fromstring(body.strip())
    symbol = doc.findtext(".//issuerTradingSymbol")
    owners = [int(v.text) for v in doc.findall(".//rptOwnerCik")]
    if OWNER not in owners or int(doc.findtext(".//issuerCik")) == OWNER:
        return "other",symbol
    codes = {e.text for e in doc.findall(".//transactionCode")}
    if "P" not in codes or "S" in codes:
        return "other activity",symbol
    rows = doc.findall(".//nonDerivativeTransaction")
    buys = [r for r in rows if r.findtext("transactionCoding/transactionCode")=="P"]
    if not buys or any("common" not in r.findtext("securityTitle/value","").lower() or
                       r.findtext("transactionAmounts/transactionAcquiredDisposedCode/value")!="A"
                       for r in buys):
        return "other security",symbol
    return "purchase",symbol


def collect():
    agent = Settings.from_env().user_agent
    ROOT.mkdir(exist_ok=True,parents=True)
    if not INDEX.exists():
        url = "https://data.sec.gov/submissions/CIK0001067983.json"
        with urlopen(Request(url,headers={"User-Agent":agent}),timeout=20) as f:
            store(INDEX,json.load(f))
    recent = load(INDEX)["filings"]["recent"]
    rows = []
    for i,form in enumerate(recent["form"]):
        day = recent["filingDate"][i]
        if form!="4" or not "2025-01-01"<=day<="2026-12-18":
            continue
        key = recent["accessionNumber"][i]
        path = ROOT/(key+".txt")
        if not path.exists():
            sleep(.65)
            raw = fetch(f"edgar/data/{OWNER}/{key}.txt",agent,3000000)
            if not raw.startswith(b"<SEC-DOCUMENT>"+key.encode()) or not raw.rstrip().endswith(b"</SEC-DOCUMENT>"):
                raise ValueError("Unexpected filing")
            path.write_bytes(raw)
        raw = path.read_bytes()
        label,symbol = parse(raw)
        rows.append((day,key,label,symbol))
        if len(rows)%10==0:
            print(len(rows),Counter(r[2] for r in rows),flush=True)
    return sorted(rows)


if __name__=="__main__":
    rows = collect()
    print(Counter((label,symbol) for day,key,label,symbol in rows))
    print([(day,symbol) for day,key,label,symbol in rows if label=="purchase"])
