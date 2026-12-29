"""Join same-day SEC disclosures by issuer, for review only."""
from collections import defaultdict
from datetime import date
from pathlib import Path
import sys

from analysis.eight_k_scan import reconcile
from analysis.form4_recover import ARCHIVE, ROOT, LINK, Settings, daily_index, load, verified
from finance_ai.timeutils import utc_now


def join(rows, filings):
    by_issuer = defaultdict(list)
    for accession, row in rows.items():
        for cik in set(map(int, row["ciks"])):
            by_issuer[cik].append((accession, sorted(set(row["items"]))))
    matches = {}
    for key, cik, result in filings:
        if key in matches:
            raise ValueError("Duplicate ownership report")
        matches[key] = (result["symbol"], len(result["purchases"]), by_issuer.get(cik, []))
    return matches


def reports(groups, covered):
    for key in sorted(covered):
        path = ROOT / (key + ".json")
        if path.exists():
            item = load(path)
            cik = int(LINK.fullmatch(item["url"])[1])
        else:
            path, = ARCHIVE.glob(key + "-*.json")
            item = load(path)
            cik = item["cik"]
        if cik not in groups[key]:
            raise ValueError("Unindexed issuer")
        yield key, cik, item["result"]


def main(day):
    groups, checksum = daily_index(day, Settings.from_env().user_agent)
    stamp = day.strftime("%Y%m%d")
    root = Path("research_runs")
    snapshot = load(root / f"results-{stamp}" / "verified.json")
    if checksum != snapshot["checksum"]:
        raise ValueError("Mismatched daily indexes")
    raw = (root / f"master.{stamp}.idx").read_bytes()
    rows = reconcile(raw, snapshot["hits"], day.isoformat(), checksum)
    matches = join(rows, reports(groups, verified(groups)))
    print(utc_now().isoformat(), "covered", len(matches), "of", len(groups),
          "with same-day 8-K", sum(bool(m[2]) for m in matches.values()))
    for key, (symbol, purchases, events) in matches.items():
        if purchases:
            print(key, symbol, purchases, "purchase rows", events or "No same-day 8-K")


if __name__ == "__main__":
    main(date.fromisoformat(sys.argv[1]))
