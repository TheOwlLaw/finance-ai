"""Recover SEC index gaps into a separate, timestamped research archive."""
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import re
from time import sleep
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree.ElementTree import ParseError

from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_intake import LIMIT, ROOT, Settings, parse, screen
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import utc_now

ARCHIVE = Path("research_runs/form4-index-review")
INDEX = Path("research_runs/master.20261218.idx")
PIN = "b2a6297c3305091ecd664e30182057f1e4452b663a7e115dbc813b15c9c1c29f"


def entries(raw, day):
    groups = defaultdict(dict)
    for line in raw.decode("latin1").splitlines():
        if "|4|" not in line:
            continue
        cik, _, form, date, path = line.split("|")
        match = re.fullmatch(r"edgar/data/([0-9]+)/([0-9]{10}-[0-9]{2}-[0-9]{6})[.]txt", path)
        if not match or match[1] != cik or date != day or form != "4":
            raise ValueError("Invalid index row")
        groups[match[2].replace("-", "")][int(cik)] = path
    return groups


def review(raw, key, cik, ticker):
    header = raw.split(b"<DOCUMENT>", 1)[0]
    accession = re.findall(rb"ACCESSION NUMBER:\s*([0-9-]+)", header)
    stamp, = re.findall(rb"<ACCEPTANCE-DATETIME>([0-9]{14})", header)
    if accession != [f"{key[:10]}-{key[10:12]}-{key[12:]}".encode()]:
        raise ValueError("Wrong accession")
    accepted = datetime.strptime(stamp.decode(), "%Y%m%d%H%M%S").replace(tzinfo=NY)
    checked = utc_now()
    if accepted > checked:
        raise ValueError("Future acceptance")
    result = parse(raw, cik)
    if result["symbol"] != ticker:
        raise ValueError("Ticker mismatch")
    return dict(key=key, cik=cik, checked=checked.isoformat(), accepted=accepted.isoformat(),
                result=result, value=str(screen(result, accepted.isoformat())))


def main():
    if not INDEX.exists():
        req = Request("https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/master.20261218.idx",
                      headers={"User-Agent": Settings.from_env().user_agent})
        with urlopen(req, timeout=18) as stream:
            data = stream.read(10000000)
        if sha256(data).hexdigest() != PIN:
            raise ValueError("Changed daily index")
        INDEX.parent.mkdir(exist_ok=True)
        with INDEX.open("xb") as stream:
            stream.write(data)
    raw = INDEX.read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("Unexpected index")
    groups = entries(raw, "20261218")
    mapping = json.loads(Path("data/ownership_tickers.json").read_bytes())
    tickers = {int(r["cik_str"]): r["ticker"] for r in list(mapping.values())[:500]}
    todo = [(key, cik, paths[cik]) for key, paths in groups.items()
            if not (ROOT / (key + ".json")).exists() for cik in paths if cik in tickers]
    print("Indexed, scoped", len(groups), len(todo), flush=True)
    ARCHIVE.mkdir(exist_ok=True)
    agent = Settings.from_env().user_agent
    failures = count = 0
    for key, cik, path in todo:
        target = ARCHIVE / f"{key}-{cik}.json"
        if not target.exists():
            sleep(1)
            try:
                req = Request("https://www.sec.gov/Archives/" + path, headers={"User-Agent": agent})
                with urlopen(req, timeout=12) as stream:
                    data = stream.read(LIMIT + 1)
                failures = 0
                item = review(data, key, cik, tickers[cik])
                store(target, item)
            except (URLError, TimeoutError, ConnectionError) as exc:
                failures += 1
                print(key, getattr(exc, "code", type(exc).__name__), flush=True)
                if failures >= 3 or getattr(exc, "code", None) in (403, 429):
                    break
                continue
            except (ValueError, ParseError) as exc:
                print(key, str(exc)[:65], flush=True)
                continue
        item = load(target)
        if item["key"] != key or item["cik"] != cik or item["result"]["symbol"] != tickers[cik]:
            raise ValueError("Archive mismatch")
        count += 1
        if float(item["value"]) > 0:
            print(tickers[cik], key, item["value"], flush=True)
    print("Verified", count)


if __name__ == "__main__":
    main()
