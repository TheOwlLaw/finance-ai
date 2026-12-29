"""Additional company mentions in archived statement searches. Review only."""
from datetime import timedelta
from pathlib import Path
import re
from analysis import statement_hour_pairs as search

ALIASES = {
    "Hewlett Packard Enterprise":"HPE", "HPE":"HPE", "AstraZeneca":"AZN",
    "Eli Lilly":"LLY", "Bank of America":"BAC", "NI Holdings":"NODK",
    "Broadcom":"AVGO", "Walmart":"WMT", "JPMorgan":"JPM", "JP Morgan":"JPM",
    "Johnson & Johnson":"JNJ", "ExxonMobil":"XOM", "Chevron":"CVX",
    "Costco":"COST", "Netflix":"NFLX", "Morgan Stanley":"MS",
    "Goldman Sachs":"GS", "Wells Fargo":"WFC", "Citigroup":"C",
    "Qualcomm":"QCOM", "Salesforce":"CRM", "Airbnb":"ABNB",
    "Taiwan Semiconductor":"TSM", "TSMC":"TSM", "IBM":"IBM",
}


def symbols(title):
    text = " ".join(title.rsplit(" - ",1)[0].split())
    return sorted({ticker for alias,ticker in ALIASES.items()
                   if re.search(r"(?<!\w)"+re.escape(alias)+r"(?!\w)",text,
                                0 if alias.isupper() else re.I)})


def report(root, now):
    seen = {}
    elapsed = min(search.COUNT,max(0,(now-search.START)//search.STEP+1))
    for path in sorted((root/search.BASE).glob("*.json")):
        row = search.load(path)
        if row.get("evidence_version")!=1 or "error" in row:
            continue
        at = search.parse_timestamp(row["end"])
        if at>now or not search.summary([row],elapsed,origin=search.START)["paired"]:
            continue
        search.verify(row)
        for feed,items in row["details"].items():
            for key,item in items.items():
                names = symbols(item["title"])
                if not names:
                    continue
                data = seen.setdefault(key,dict(at=at,times=set(),feeds=set(),
                                                names=names,title=item["title"]))
                data["times"].add(search.parse_timestamp(item["published"]))
                data["feeds"].add(feed)
                data["at"] = min(data["at"],at)
    return [{"First saved (UTC)":v["at"].strftime("%Y-%m-%d %H:%M:%S"),
             "Ticker":", ".join(v["names"]),"Search":", ".join(sorted(v["feeds"])),
             "Headline":v["title"]}
            for v in sorted(seen.values(),key=lambda x:x["at"],reverse=True)
            if len(v["times"])==1 and timedelta(0)<=v["at"]-min(v["times"])<=timedelta(minutes=15)]


if __name__=="__main__":
    for r in report(Path.cwd(),search.utc_now()):
        print(r["Ticker"],r["Search"],ascii(r["Headline"][:60]))
