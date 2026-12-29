"""Track first receipts of alternate purchase wording without creating trades."""
from analysis.disclosed_purchases import BASE, QUERY, END, overlaps, load, parse_timestamp, timedelta
from finance_ai.official_statements import reports, purchase, suffix_purchase


def summarize(samples,archive,now):
    first = {}
    for sample in samples:
        at = parse_timestamp(sample["anchor"])
        if sample["query"]!=QUERY or at>now or at>=END:
            raise ValueError("Unexpected search")
        for hit in sample.get("diagnostics",{}).get("other",[]):
            pub,seen = map(parse_timestamp,(hit["published"],hit["received"]))
            s,name = hit["symbol"],hit["speaker"]
            if not at-timedelta(days=7)<=pub<=at<=seen<=now or seen>=END:
                raise ValueError("Invalid alternate receipt")
            key = s,name.casefold(),pub
            if key not in first or first[key]["received"]>seen:
                first[key] = dict(symbol=s,reported_name=name,published=pub,received=seen)
    rows = overlaps(first.values(),archive)
    return [{"Ticker":r["symbol"],"Reported official":r["reported_name"],
             "First saved UTC":r["received"].strftime("%Y-%m-%d %H:%M"),
             "Age at receipt (h)":round((r["received"]-r["published"]).total_seconds()/3600,2),
             "Prior coverage":r["prior_coverage"]}
            for r in sorted(rows,key=lambda x:(x["received"],x["symbol"]),reverse=True)]


def report(root,database,now):
    archive = reports(database,purchase)+reports(database,suffix_purchase)
    return summarize((load(p) for p in sorted((root/BASE).glob("*.json"))),archive,now)
