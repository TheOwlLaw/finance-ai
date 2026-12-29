"""Review initial SEC Schedule 13G cover pages, without inferring transactions."""
from contextlib import closing
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json
import sqlite3
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.ownership_review import LIMIT, Settings, LINK, TITLE, archive_path, utc_now
from finance_ai.ownership_study import symbols
from finance_ai.timeutils import parse_timestamp
from finance_ai.strategy_experiment import NY

NS = "{http://www.sec.gov/edgar/schedule13g}"
BASE = Path("research_runs/ownership-13g")


def parse(raw, cik, published):
    if len(raw)>LIMIT or b'<!DOCTYPE' in raw.upper() or b'\0' in raw:
        raise ValueError("Unsupported XML")
    doc = ET.fromstring(raw)
    def one(node,key):
        values = [e.text.strip() for e in node.iter(NS+key) if e.text and e.text.strip()]
        if len(values)!=1:
            raise ValueError("Missing or ambiguous field")
        return values[0]
    if one(doc,"submissionType")!="SCHEDULE 13G" or one(doc,"issuerCik")!=cik:
        raise ValueError("Wrong submission")
    day = datetime.strptime(one(doc,"eventDateRequiresFilingThisStatement"),"%m/%d/%Y").date()
    age = (published.astimezone(NY).date()-day).days
    if age<0:
        raise ValueError("Future event")
    pages = []
    for person in doc.iter(NS+"coverPageHeaderReportingPersonDetails"):
        qty = Decimal(one(person,"reportingPersonBeneficiallyOwnedAggregateNumberOfShares").replace(",",""))
        pct = float(one(person,"classPercent").rstrip("%"))
        if not qty.is_finite() or qty<0 or not 0<=pct<=100:
            raise ValueError("Invalid holding")
        pages.append((qty,pct))
    if not pages:
        raise ValueError("No cover pages")
    return {"Event":day.isoformat(),"Days to filing":age,"Reporting persons":len(pages),
            "Largest reported stake (%)":max(p for n,p in pages),
            "Repeated figures":len(set(pages))<len(pages)}


def review(root, database, fetch=False):
    mapping = symbols(json.loads((Path(database).parent/"ownership_tickers.json").read_bytes()))
    with closing(sqlite3.connect(archive_path(database).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT symbols,title,url,created,observed FROM stories WHERE source='SEC'
            AND title LIKE 'SCHEDULE 13G - %' ORDER BY observed""").fetchall()
    output = []
    seen = set()
    for ticker,title,url,created,observed in rows:
        m,link = TITLE.fullmatch(title),LINK.fullmatch(url)
        if (not m or not link or int(m[2])!=int(link[1]) or link[2]!=link[3].replace("-","")
                or mapping.get(int(m[2]))!=ticker or link[2] in seen):
            continue
        seen.add(link[2])
        path = root/BASE/(link[2]+".json")
        xml = url.rsplit("/",1)[0]+"/primary_doc.xml"
        row = {"Symbol":ticker,"SEC":url}
        output.append(row)
        try:
            if fetch and not path.exists():
                from time import sleep
                sleep(1)
                with urlopen(Request(xml,headers={"User-Agent":Settings.from_env().user_agent}),timeout=15) as response:
                    raw = response.read(LIMIT+1)
                parse(raw,m[2],parse_timestamp(created))
                publish(path,dict(url=xml,checked=utc_now().isoformat(),xml=raw.decode("utf8")))
            if not path.exists():
                row["Status"]="Awaiting document"
                continue
            saved = load(path)
            if saved["url"]!=xml or not parse_timestamp(created)<=parse_timestamp(observed)<=parse_timestamp(saved["checked"])<=utc_now():
                raise ValueError("Invalid evidence")
            row.update(parse(saved["xml"].encode("utf8"),m[2],parse_timestamp(created)))
            row["Status"]="Reviewed"
        except (OSError, ValueError, TypeError, KeyError, ET.ParseError, InvalidOperation) as exc:
            row["Status"]="Unverified "+type(exc).__name__
    return output


if __name__=="__main__":
    import sys
    from time import sleep
    watch = "--watch" in sys.argv
    while True:
        try:
            rows = review(Path.cwd(),Settings.from_env().database_path,True)
            print(utc_now(),len(rows),"matched",sum(r["Status"]=="Reviewed" for r in rows),"reviewed",flush=True)
        except (OSError, sqlite3.Error, ValueError) as exc:
            if not watch:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if not watch or utc_now()>=parse_timestamp("2027-01-29T00:00Z"):
            break
        sleep(1800)
