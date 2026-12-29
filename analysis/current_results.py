"""Read-only scan. Run python -m analysis.current_results YYYY-MM-DD."""
from datetime import date
from pathlib import Path
import sys
from analysis.eight_k_scan import collect, reconcile
from analysis.form4_recover import daily_index, Settings, NY, utc_now, load, store


def scan(day):
    today = utc_now().astimezone(NY).date()
    if day > today:
        raise ValueError("Future filing date")
    target = day.isoformat()
    stamp = day.strftime("%Y%m%d")
    root = Path("research_runs") / f"results-{stamp}"
    path = root / "verified.json"
    if day == today:
        snapshot = collect(target, root, save=False)
        print("Preliminary only", snapshot["observed"])
        rows = [h["_source"] for h in snapshot["hits"]
                if h["_source"]["form"] == "8-K" and h["_source"]["file_date"] == target]
    else:
        _, checksum = daily_index(day, Settings.from_env().user_agent)
        raw = (root.parent / f"master.{stamp}.idx").read_bytes()
        snapshot = load(path) if path.exists() else collect(target, root, save=False)
        rows = reconcile(raw, snapshot["hits"], target, snapshot.get("checksum", checksum)).values()
        if not path.exists():
            store(path, dict(snapshot, checksum=checksum, verified=utc_now().isoformat()))
        print("Reconciled", snapshot["observed"])
    results = [row for row in rows if "2.02" in row["items"]]
    print(len(rows), "8-K filings,", len(results), "results disclosures")
    for row in results:
        print(row["adsh"], row["display_names"][0][:80])


if __name__ == "__main__":
    scan(date.fromisoformat(sys.argv[1]))
