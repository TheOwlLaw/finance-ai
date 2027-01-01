"""Read-only daily EDGAR recovery. Never modify an existing signal or basket."""
import argparse
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from time import sleep
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree.ElementTree import ParseError

from analysis.form4_index import ARCHIVE, PIN, entries, review
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_intake import ROOT, LIMIT, LINK, Settings, parse
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import utc_now


def fetch(path, agent, limit):
    req = Request("https://www.sec.gov/Archives/" + path, headers={"User-Agent": agent})
    with urlopen(req, timeout=18) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Oversized document")
    return data


def daily_index(day, agent):
    if day >= utc_now().astimezone(NY).date():
        raise ValueError("Only completed dates")
    stamp = day.strftime("%Y%m%d")
    path = Path("research_runs") / f"master.{stamp}.idx"
    url = f"edgar/daily-index/{day.year}/QTR{(day.month-1)//3+1}/{path.name}"
    raw = path.read_bytes() if path.exists() else fetch(url, agent, 10000000)
    checksum = sha256(raw).hexdigest()
    if day == date(2026, 12, 18) and checksum != PIN:
        raise ValueError("Index changed")
    groups = entries(raw, stamp)
    if not groups or not raw.rstrip().endswith(b".txt"):
        raise ValueError("Missing Form 4 entries or truncated response")
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(raw)
    return groups, checksum


def recover(raw, key, paths):
    # The reporting owner's index path can point to the same filing.
    cid, = re.findall(rb"<issuerCik>\s*([0-9]+)\s*</issuerCik>", raw)
    cik = int(cid)
    if cik not in paths:
        raise ValueError("Issuer absent from index")
    ticker = parse(raw, cik)["symbol"]
    return review(raw, key, cik, ticker)


def verified(groups):
    found = set()
    for p in ROOT.glob("*.json"):
        if p.stem in groups:
            item = load(p)
            link = LINK.fullmatch(item["url"])
            if (link and link[2] == p.stem == link[3].replace("-", "")
                    and int(link[1]) in groups[p.stem]):
                found.add(p.stem)
    for p in ARCHIVE.glob("*.json"):
        key = p.stem.split("-")[0]
        if key in groups:
            item = load(p)
            if item["key"] != key or item["cik"] not in groups[key] or p.stem != f"{key}-{item['cik']}":
                raise ValueError("Mismatched archived filing")
            found.add(key)
    return found


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("day", type=date.fromisoformat)
    args.add_argument("--limit", type=int, default=40)
    opts = args.parse_args()
    if opts.limit < 0:
        args.error("Negative request limit")
    agent = Settings.from_env().user_agent
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    groups, checksum = daily_index(opts.day, agent)
    found = verified(groups)
    mapping = defaultdict(set)
    for row in json.loads(Path("data/ownership_tickers.json").read_bytes()).values():
        mapping[row["ticker"]].add(int(row["cik_str"]))
    print(opts.day, checksum, "indexed", len(groups), "covered", len(found), flush=True)
    missing = sorted(set(groups) - found)
    failures = 0
    for i, key in enumerate(missing[:opts.limit], 1):
        paths = groups[key]
        sleep(1)
        try:
            raw = fetch(next(iter(paths.values())), agent, LIMIT)
            failures = 0
            item = recover(raw, key, paths)
            cik = item["cik"]
            symbol = item["result"]["symbol"]
            item["index_sha"] = checksum
            item["mapped"] = mapping[symbol] == {cik}
            if not item["mapped"]:
                item["value"] = "0"
            store(ARCHIVE / f"{key}-{cik}.json", item)
            found.add(key)
            if float(item["value"]) > 0:
                print("Review", key, symbol, item["value"], flush=True)
        except (URLError, TimeoutError, ConnectionError) as exc:
            failures += 1
            print(key, getattr(exc, "code", type(exc).__name__), flush=True)
            if failures >= 3 or getattr(exc, "code", None) in (403, 429):
                break
        except (ValueError, ParseError, TypeError) as exc:
            print(key, type(exc).__name__, flush=True)
        if i % 25 == 0:
            print("Checked", i, "covered", len(found), flush=True)
    print("Verified coverage", len(verified(groups)), "of", len(groups))


if __name__ == "__main__":
    main()
