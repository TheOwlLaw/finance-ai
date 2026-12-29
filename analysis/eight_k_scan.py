"""Reconcile SEC full-text search metadata to Friday's complete 8-K index."""
from collections import Counter
from datetime import date
from analysis.form4_recover import daily_index
from urllib.parse import urlencode
from analysis.form4_index import INDEX, PIN
from analysis.form4_recover import Settings, Request, urlopen, load, store, sha256, json, Path, sleep, utc_now

ROOT = Path("research_runs/eight-k-20261218")
DAY = "2026-12-18"


def collect(day=DAY, root=ROOT, *, save=True):
    path = root / "metadata.json"
    if not save or not path.exists():
        root.mkdir(parents=True, exist_ok=True)
        hits = []
        agent = Settings.from_env().user_agent
        while True:
            params = dict(forms="8-K", dateRange="custom", startdt=day, enddt=day)
            params["from"] = len(hits)
            url = "https://efts.sec.gov/LATEST/search-index?" + urlencode(params)
            with urlopen(Request(url, headers={"User-Agent": agent}), timeout=20) as f:
                result = json.load(f)["hits"]
            hits.extend(result["hits"])
            if result["total"]["relation"] != "eq" or not result["hits"] or len(hits)>1000:
                raise ValueError("Unexpected pagination")
            if len(hits) == result["total"]["value"]:
                break
            sleep(.7)
        snapshot = dict(hits=hits, observed=utc_now().isoformat())
        if not save:
            return snapshot
        store(path, snapshot)
    return load(path)


def reconcile(raw, hits, target=DAY, checksum=None):
    if sha256(raw).hexdigest() != (checksum or PIN):
        raise ValueError("Daily index changed")
    expected = {}
    for line in raw.decode("latin1").splitlines():
        if "|8-K|" not in line:
            continue
        cik, name, form, day, path = line.split("|")
        if day != target.replace("-", ""):
            raise ValueError("Wrong index date")
        expected.setdefault(Path(path).stem, set()).add(int(cik))
    found = {}
    for hit in hits:
        row = hit["_source"]
        if row["form"] != "8-K":
            continue
        key = row["adsh"]
        if (row["file_date"] != target or key in found or key not in expected or
                not hit["_id"].startswith(key+":") or
                expected[key] != set(map(int,row["ciks"]))):
            raise ValueError(("Mismatch",key))
        found[key] = row
    if found.keys() != expected.keys():
        raise ValueError(("Incomplete coverage", sorted(expected.keys()-found.keys())[:5]))
    return found


def verified_rows():
    if not INDEX.exists():
        daily_index(date.fromisoformat(DAY), Settings.from_env().user_agent)
    return reconcile(INDEX.read_bytes(), collect()["hits"])


if __name__ == "__main__":
    rows = verified_rows()
    print(len(rows),Counter(item for r in rows.values() for item in r["items"]))
    for key,r in rows.items():
        if "2.02" in r["items"]:
            print(key,r["display_names"][0][:70],r["items"])
