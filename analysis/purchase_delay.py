"""Historical review of delayed public-official purchase headlines. No orders."""
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import mean

from finance_ai.afternoon_breadth import load, store
from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.official_statements import reports, purchase, PURCHASE_POLICY
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now


def baskets(rows, calendar):
    previous, groups = {}, defaultdict(list)
    for row in sorted(rows, key=lambda r:(parse_timestamp(r["observed"]),r["url"])):
        seen, pub = parse_timestamp(row["observed"]), parse_timestamp(row["published"])
        symbol = row["symbol"]
        if not pub or seen-pub <= timedelta(hours=6):
            continue
        if symbol in previous and seen-previous[symbol] < timedelta(days=7):
            continue
        day = next(d for d in calendar if stamp(d,"open") >= seen+timedelta(minutes=15))
        groups[day["date"]].append(symbol)
        previous[symbol] = seen
    return dict(groups)


def measure(groups, prices):
    by_day = {}
    for day, names in groups.items():
        def growth(s):
            bar = prices[s][day]
            return bar["c"]/bar["o"]
        by_day[day] = 100*(mean(growth(s) for s in names)*.999/1.001-growth("SPY"))
    gaps = sorted(by_day.values())
    if not gaps:
        raise ValueError("No completed baskets")
    return dict(daily_pp=by_day, mean_pp=mean(gaps), wins=sum(g>1e-10 for g in gaps),
                without_best_pp=mean(gaps[:-1]) if len(gaps)>1 else None)


def run():
    start, end = "2026-12-16", "2026-12-24"
    rows = [r for r in reports(Settings.from_env().database_path,purchase)
            if start <= r["observed"][:10] < end]
    key = digest([PURCHASE_POLICY,sorted((r["observed"],r["published"],r["symbol"],digest(r["url"])) for r in rows)])
    path = Path("research_runs/purchase-delay")/(key+".json")
    if not path.exists():
        broker, market = clients()
        calendar = broker.calendar(start,end)
        if market.feed != "sip" or utc_now() < stamp(calendar[-1],"close")+timedelta(minutes=16):
            raise ValueError("Incomplete data window")
        groups = baskets(rows,calendar)
        names = sorted({"SPY"} | {s for basket in groups.values() for s in basket})
        raw = market.daily_bars_batch(names,start,stamp(calendar[-1],"close").isoformat())
        measure(groups,{s:daily_prices(v) for s,v in raw.items()})
        path.parent.mkdir(parents=True,exist_ok=True)
        store(path,dict(key=key,calendar=calendar,raw=raw))
    saved = load(path)
    if saved["key"] != key:
        raise ValueError("Archive mismatch")
    groups = baskets(rows,saved["calendar"])
    print(len(rows),groups)
    print(measure(groups,{s:daily_prices(v) for s,v in saved["raw"].items()}))


if __name__ == "__main__":
    run()
