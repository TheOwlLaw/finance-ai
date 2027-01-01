"""Exploratory position-size split of the original sampled Form 4 outcomes."""
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile

ROOT = Path("research_runs/sec-insider-purchases-v1")


def classify(rows):
    if len(rows) != 1:
        return "unknown"
    row = rows[0]
    if (row["TRANS_CODE"] != "P" or row["DIRECT_INDIRECT_OWNERSHIP"] != "D"
            or row["TRANS_ACQUIRED_DISP_CD"] != "A" or row["SHRS_OWND_FOLWNG_TRANS_FN"]
            or not row["SHRS_OWND_FOLWNG_TRANS"]):
        return "unknown"
    bought = Decimal(row["TRANS_SHARES"])
    ending = Decimal(row["SHRS_OWND_FOLWNG_TRANS"])
    if not bought.is_finite() or not ending.is_finite() or bought <= 0 or ending < bought:
        return "unknown"
    if bought == ending:
        return "new"
    return "large" if 4 * bought >= ending - bought else "small"


def lookup(reports, keys):
    selected = defaultdict(list)
    wanted = {key.encode() for key in keys}
    for report in reports:
        path = Path("data/sec_insider") / report["archive"]
        if sha256(path.read_bytes()).hexdigest() != report["archive_hash"]:
            raise ValueError("SEC archive changed")
        with ZipFile(path) as archive, archive.open("NONDERIV_TRANS.tsv") as stream:
            header = stream.readline().decode("utf-8-sig").rstrip("\r\n").split("\t")
            if header[0] != "ACCESSION_NUMBER":
                raise ValueError("Unexpected SEC format")
            for line in stream:
                if line.partition(b"\t")[0] in wanted:
                    values = line.decode().rstrip("\r\n").split("\t")
                    selected[values[0]].append(dict(zip(header, values, strict=True)))
    if set(selected) != keys:
        raise ValueError("Incomplete filing match")
    return {key: classify(rows) for key, rows in selected.items()}


def summarize(rows):
    issuers = defaultdict(list)
    observed, stress = [], []
    for row in rows:
        gap = row["excess_return"]
        if gap is not None:
            observed.append(gap)
            issuers[row["issuer_cik"]].append(gap)
        stress.append(gap if gap is not None else -1 - row["benchmark_return"])
    def pct(x):
        return round(100*x, 2)
    return (len(observed), len(rows), pct(mean(observed)) if observed else None,
            pct(median(observed)) if observed else None,
            pct(mean(map(mean, issuers.values()))) if issuers else None,
            pct(mean(stress)) if stress else None)


def main():
    study = json.loads((ROOT / "results.json").read_bytes())
    filings = json.loads((ROOT / "filings.json").read_bytes())
    if study["signals_hash"] != filings["signals_hash"]:
        raise ValueError("Sample changed")
    periods = study["periods"]
    keys = {r["accession"] for p in periods.values() for r in p["base"]["outcomes"]}
    labels = lookup(filings["reports"], keys)
    print("period cost group measured total mean median issuer_mean missing_loss")
    for period, cases in periods.items():
        for case in cases.values():
            groups = defaultdict(list)
            for row in case["outcomes"]:
                if row["entry_session"] <= row["filing_date"]:
                    raise ValueError("Premature entry")
                groups[labels[row["accession"]]].append(row)
            for group, rows in sorted(groups.items()):
                print(period, case["one_way_cost_bps"], group, *summarize(rows))


if __name__ == "__main__":
    main()
