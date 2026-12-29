"""Fixed pre-publication reference for the two reported stock baskets."""
from datetime import timedelta
from pathlib import Path
from statistics import mean, median
from analysis import official_sales_pair as pair
from finance_ai.leadership_forward import stamp

BASE = pair.sales.ROOT/"prior"


def summarize(rows):
    if len(set(r["date"] for r in rows)) != len(rows):
        raise ValueError("Repeated session")
    valid = [r for r in rows if r["gap"] is not None]
    values = [r["gap"] for r in valid]
    return dict(total=len(rows),paired=len(valid),wins=sum(v>0 for v in values),
                mean_pp=mean(values) if valid else None,median_pp=median(values) if valid else None,
                purchase_pp=mean(r["purchases"] for r in valid) if valid else None,
                sale_pp=mean(r["sales"] for r in valid) if valid else None)


def prior(root, fetch=False):
    call = pair.plan(root)
    saved = pair.load(root/pair.sales.ROOT/"paired.json")
    if saved["call"]!=call or pair.parse_timestamp(saved["registered"])>=pair.ENTRY:
        raise ValueError("Registration mismatch")
    names = sorted(call["baskets"]["purchases"]+call["baskets"]["sales"])
    folder = root/BASE
    if fetch:
        broker,market = pair.clients()
        days = broker.calendar("2026-11-23","2026-12-22")
        if len(days)!=21:
            raise ValueError("Calendar incomplete")
        for day in days:
            path = folder/(day["date"]+".json")
            if not path.exists():
                raw = dict(first=pair.latest(market,stamp(day,"open")+timedelta(minutes=7),names),
                           last=pair.latest(market,stamp(day,"close")-timedelta(seconds=5),names))
                pair.publish(path,dict(names=names,day=day,raw=raw))
            if pair.load(path)["day"]!=day:
                raise ValueError("Changed session")
    rows = []
    for path in sorted(folder.glob("*.json")):
        data = pair.load(path)
        day = data["day"]
        if path.stem!=day["date"] or data["names"]!=names:
            raise ValueError("Changed quote sample")
        row = dict(date=path.stem)
        for label in ("purchases","sales"):
            result = pair.replay(call["baskets"][label], stamp(day,"open")+timedelta(minutes=7),
                                 stamp(day,"close")-timedelta(seconds=5),data["raw"])
            row[label] = result["gap_pp"] if result["entered"] else None
            row[label+"_entered"] = result["entered"]
        row["gap"] = None if None in row.values() else row["purchases"]-row["sales"]
        rows.append(row)
    if len(rows)!=21 or rows[0]["date"]!="2026-11-23" or rows[-1]["date"]!="2026-12-22":
        raise ValueError("Incomplete sample")
    if pair.digest(rows)!="661faae14316558968aefe38a98afff953b9d5fc462904baa12ec8ad81444bbb":
        raise ValueError("Changed historical scores")
    return rows


if __name__=="__main__":
    rows = prior(Path.cwd(),True)
    print(summarize(rows),pair.digest(rows))
    print([r["date"] for r in rows if r["gap"] is None])
