"""Historical executive coverage versus market and semiconductor peers."""
from datetime import timedelta
from analysis.praise_delay import Settings, review, clients, boundary, stamp, parse_timestamp, utc_now, entry
from finance_ai.official_statements import reports

SYMBOLS = ("NVDA","SPY","SMH")
LIMITS = dict(max_age_seconds=15,max_spread_bps=15,max_skew_seconds=5)


def session(calendar, received):
    for day in calendar:
        start = entry(day,received)
        end = stamp(day,"close")-timedelta(seconds=5)
        if start<end:
            return start,end
    raise ValueError("No eligible session")


def gaps(first,last):
    moves = {s:100*(last[s]["bid"]/first[s]["ask"]*9990/10010-1) for s in SYMBOLS}
    return {**moves,"vs SPY":moves["NVDA"]-moves["SPY"],"vs SMH":moves["NVDA"]-moves["SMH"]}


def main():
    db = Settings.from_env().database_path
    unique = {r["url"]:r for r in [*reports(db),*review(db)]
              if r["symbol"]=="NVDA" and r["speaker"]=="Trump" and r["subject"].startswith("Executive")
              and r["observed"][:10] in ("2026-12-15","2026-12-17")}
    if len(unique)!=2:
        raise ValueError("Review changed sample")
    broker,market = clients()
    calendar = broker.calendar("2026-12-15","2026-12-18")
    for row in sorted(unique.values(),key=lambda r:r["observed"]):
        received = parse_timestamp(row["observed"])
        delay = received-parse_timestamp(row["published"])
        start,end = session(calendar,received)
        if delay<timedelta(0) or utc_now()<end+timedelta(minutes=16):
            raise ValueError("Check receipt or session")
        first,last = [boundary(market,t,LIMITS,SYMBOLS) for t in (start,end)]
        print(start.isoformat(),round(delay.total_seconds()/60,2),
              {k:round(v,4) for k,v in gaps(first,last).items()})


if __name__=="__main__":
    main()
