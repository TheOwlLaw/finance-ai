"""Date-only agency evidence. Retrospective comparison, never a live signal."""
from datetime import date, timedelta
from pathlib import Path
from analysis.settlement_quotes import BASE, measure, selected, digest, utc_now, Settings
from finance_ai.leadership_forward import stamp
from finance_ai.official_deals import read_deals, settlements

CASE_URL = "https://www.ftc.gov/legal-library/browse/cases-proceedings/2423011-google-gemini"
CASE_DATE = date(2026,12,16)
RECAP = "https://www.whitehouse.gov/releases/2026/12/at-historic-pace-the-trump-administration-is-racking-up-big-wins-on-security-trade-energy-and-more/"


def matched(records):
    return [r for r in records if r["sources"] and r["sources"][0]==RECAP and
            (r["symbol"],r["agency"],r["dollars"])==("GOOGL","FTC",1000000000)]


def comparison(root,records,now,write=False):
    rows = []
    for event in selected(matched(records),now,True):
        day = dict(date="2026-12-17",open="09:30",close="16:00")
        start = stamp(day,"open")+timedelta(minutes=5)
        end = stamp(day,"close")-timedelta(seconds=5)
        historical = dict(symbol=event["symbol"],peer=event["peer"],
                          identity=digest([CASE_URL,CASE_DATE.isoformat()]),
                          start=start.isoformat(),end=end.isoformat())
        for label,folder,item in (("After FTC case date","Agency",historical),
                                  ("After local recap","Historical",event)):
            row, = measure(root/BASE/folder,[item],now,write)
            rows.append({"Session":label,**row})
    return rows


if __name__=="__main__":
    records = read_deals(Settings.from_env().database_path,settlements)
    print(comparison(Path.cwd(),records,utc_now(),True))
