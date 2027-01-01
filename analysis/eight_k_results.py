"""Review Friday earnings exhibits separately from the prospective filing cohort."""
import re
from analysis.eight_k_scan import ROOT, verified_rows, Settings, sleep, sha256, utc_now, load, store
from analysis.form4_recover import fetch
from finance_ai.filing_research import FilingText
from finance_ai.filing_exhibits import guidance_statements


def exhibits(data, key):
    if not data.startswith(b"<SEC-DOCUMENT>"+key.encode()+b".txt") or not data.rstrip().endswith(b"</SEC-DOCUMENT>"):
        raise ValueError("Incomplete or unrelated filing")
    out = []
    for doc in re.findall(rb"<DOCUMENT>(.*?)</DOCUMENT>",data,re.S):
        if not re.search(rb"<TYPE>EX-99(?:[.\-]\d+)?\s",doc):
            continue
        parser = FilingText()
        parser.feed(doc.split(b"<TEXT>",1)[-1].decode("utf8","replace"))
        parser.close()
        text = parser.text(preserve_blocks=True)
        out.append(dict(text=text,claims=guidance_statements(text)))
    return out


def archive(key, cik):
    path = ROOT / (key+".json")
    if not path.exists():
        sleep(.7)
        raw = fetch(f"edgar/data/{cik}/{key}.txt",Settings.from_env().user_agent,15000000)
        store(path,dict(key=key,sha=sha256(raw).hexdigest(),observed=utc_now().isoformat(),
                        exhibits=exhibits(raw,key)))
    item = load(path)
    if item["key"] != key:
        raise ValueError("Accession mismatch")
    return item


def main():
    rows = verified_rows()
    for key, row in rows.items():
        if "2.02" not in row["items"]:
            continue
        item = archive(key,int(row["ciks"][0]))
        print(key,[(len(e["text"]),[c["statement_direction"] for c in e["claims"]])
                   for e in item["exhibits"]],flush=True)


if __name__ == "__main__":
    main()
