"""Join same-day SEC disclosures by issuer, for review only."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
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


def possible_duplicates(filings):
    """Flag matching economics across accessions. Never merge on price alone."""
    trades = defaultdict(set)
    for key, cik, result in filings:
        for tx in result["purchases"]:
            security = " ".join(tx["security"].casefold().split())
            identity = (cik, tx["day"], security, Decimal(tx["shares"]), Decimal(tx["price"]))
            trades[identity].add(key)
    return {trade: sorted(keys) for trade, keys in trades.items() if len(keys) > 1}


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
    filings = list(reports(groups, verified(groups)))
    matches = join(rows, filings)
    print(utc_now().isoformat(), "covered", len(matches), "of", len(groups),
          "with same-day 8-K", sum(bool(m[2]) for m in matches.values()))
    for trade, keys in possible_duplicates(filings).items():
        _, when, title, shares, price = trade
        print("Check shared ownership", matches[keys[0]][0], when, title, shares, price, keys)
    for key, (symbol, purchases, events) in matches.items():
        if purchases:
            print(key, symbol, purchases, "purchase rows", events or "No same-day 8-K")


if __name__ == "__main__":
    main(date.fromisoformat(sys.argv[1]))
