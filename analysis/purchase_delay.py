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


def baskets(rows, calendar, *, latency=None, attribution=False):
    previous, groups = {}, defaultdict(list)
    for row in sorted(rows, key=lambda r:(parse_timestamp(r["observed"]),r["url"])):
        seen, pub = parse_timestamp(row["observed"]), parse_timestamp(row["published"])
        symbol = row["symbol"]
        if not pub or seen-pub <= timedelta(hours=6):
            continue
        if symbol in previous and seen-previous[symbol] < timedelta(days=7):
            continue
        # Fix inclusion and deduplication at actual receipt. Only move the modeled entry.
        if latency is not None and (latency < 0 or pub.date().isoformat() < calendar[0]["date"]):
            raise ValueError("Invalid latency or truncated publication calendar")
        available = seen if latency is None else min(seen, pub+timedelta(minutes=latency))
        day = next(d for d in calendar if stamp(d,"open") >= available+timedelta(minutes=15))
        groups[day["date"]].append((row["speaker"], symbol) if attribution else symbol)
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


def paired(actual, earlier, prices):
    """Keep the original receipt-day weights even when faster intake splits a batch."""
    def index(groups):
        result = {}
        for day, symbols in groups.items():
            for symbol in symbols:
                if symbol in result:
                    raise ValueError("Expected one entry per symbol in this sample")
                result[symbol] = day
        return result
    base, fast = index(actual), index(earlier)
    if base.keys() != fast.keys() or any(fast[s] > base[s] for s in base):
        raise ValueError("Changed sample or later entry")
    original = measure(actual, prices)["daily_pp"]
    deltas = {}
    for day, names in actual.items():
        gaps = [measure({fast[s]:[s]},prices)["mean_pp"] for s in names]
        deltas[day] = mean(gaps)-original[day]
    omissions = {d:mean(v for k,v in deltas.items() if k!=d) for d in deltas} if len(deltas)>1 else {}
    return dict(omit_one_delta_pp=omissions, moved=sum(fast[s]!=base[s] for s in base), delta_by_batch=deltas,
                mean_delta_pp=mean(deltas.values()), faster_pp=mean(original.values())+mean(deltas.values()))


def speaker_balance(groups, prices):
    """Equal sessions, equal speakers per session, equal names per speaker."""
    daily, counts = {}, {}
    for day, pairs in groups.items():
        buckets = defaultdict(list)
        for speaker, symbol in pairs:
            buckets[speaker].append(symbol)
        counts[day] = sorted(map(len, buckets.values()))
        daily[day] = mean(measure({day: names}, prices)["mean_pp"] for names in buckets.values())
    return dict(counts=counts, daily_pp=daily, mean_pp=mean(daily.values()),
                omit_day_pp={d: mean(v for k, v in daily.items() if k != d)
                             for d in daily if len(daily) > 1})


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
    prices = {s:daily_prices(v) for s,v in saved["raw"].items()}
    print(measure(groups,prices))
    attributed = baskets(rows, saved["calendar"], attribution=True)
    print(speaker_balance(attributed, prices))
    for symbol in sorted({s for names in groups.values() for s in names}):
        reduced = {d: [pair for pair in pairs if pair[1] != symbol] for d, pairs in attributed.items()}
        if all(reduced.values()):
            print("without", symbol, speaker_balance(reduced, prices)["mean_pp"])
    for minutes in (0, 60, 360):
        earlier = baskets(rows, saved["calendar"], latency=minutes)
        print(minutes, earlier, paired(groups, earlier, prices))


if __name__ == "__main__":
    run()
