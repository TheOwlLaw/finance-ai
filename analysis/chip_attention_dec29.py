"""One prospective relative volatility call. No order methods."""
from pathlib import Path
from datetime import timedelta
from statistics import median
import sys
from time import sleep
from analysis import statement_hour_pairs as search
from analysis.forecast_watch import publish
from analysis.sector_event import gaps, SYMBOLS, digest, load, clients, stamp, parse_timestamp, utc_now

ROOT = Path("research_runs/chip-attention-dec29")
CALL = Path("analysis/chip_attention_dec29.json")
DAY = "2026-12-29"
KEY = "d675550a61b9b9d5d45997307ba92a91e289406512edcd11353a43389786677f"
PIN = "01495aaea4f6ee9d032d969a66e2e2a98cae553e7fe5f2ee0bdbe2a06950dac8"


def validate(record,day,days,at):
    search.verify(record)
    item = record["details"]["hour"][KEY]
    end = parse_timestamp(record["end"])
    if (not search.summary([record],search.COUNT,origin=search.START)["paired"]
            or not end<=at<stamp(day,"open")-timedelta(minutes=15)
            or end-parse_timestamp(item["published"])>timedelta(minutes=15)
            or day["date"]!=DAY or len(days)!=20 or days!=sorted(set(days)) or days[-1]>=DAY):
        raise ValueError("Invalid event or lookback")


def check(register=False):
    broker,market = clients()
    day, = broker.calendar(DAY,DAY)
    days = [d["date"] for d in broker.calendar("2026-11-01","2026-12-28")][-20:]
    record = load(search.BASE/"002.json")
    def clock():
        now = parse_timestamp(broker.clock()["timestamp"])
        if market.feed!="sip" or abs((utc_now()-now).total_seconds())>30:
            raise ValueError("Feed or clock mismatch")
        return now
    path = ROOT/"baseline.json"
    if register and not CALL.exists():
        if not path.exists():
            publish(path,market.daily_bars_batch(SYMBOLS,days[0],days[-1]+"T23:59:59Z"))
        raw = load(path)
        threshold = median(gaps(raw,days))
        now = clock()
        validate(record,day,days,now)
        publish(CALL,dict(event=digest(record),key=KEY,day=day,days=days,baseline=digest(raw),
                          recorded=now.isoformat(),median_pp=threshold,
                          rule="Absolute SOXX minus SPY open-to-close return exceeds prior 20-session median. No orders."))
        return digest(load(CALL))
    call = load(CALL)
    now = clock()
    raw = load(path)
    recorded = parse_timestamp(call["recorded"])
    validate(record,day,days,recorded)
    if (digest(call)!=PIN or recorded>now or call["event"]!=digest(record) or call["day"]!=day
            or days!=call["days"] or digest(raw)!=call["baseline"] or call["key"]!=KEY
            or median(gaps(raw,days))!=call["median_pp"]):
        raise ValueError("Changed registration")
    due = stamp(day,"close")+timedelta(minutes=16)
    if now<due:
        return dict(status="pending",threshold_pp=call["median_pp"],due=due.isoformat())
    out = ROOT/"outcome.json"
    if not out.exists():
        bars = market.daily_bars_batch(SYMBOLS,DAY,stamp(day,"close").isoformat())
        gaps(bars,[DAY])
        publish(out,dict(pin=PIN,checked=now.isoformat(),bars=bars))
    return outcome(load(out),call,now)


def outcome(result,call,now):
    due = stamp(call["day"],"close")+timedelta(minutes=16)
    if digest(call)!=PIN:
        raise ValueError("Changed forecast")
    if result["pin"]!=PIN or not due<=parse_timestamp(result["checked"])<=now:
        raise ValueError("Invalid outcome")
    gap, = gaps(result["bars"],[DAY])
    return dict(status="measured",gap_pp=gap,above=gap>call["median_pp"])


if __name__=="__main__":
    if "--watch" not in sys.argv:
        print(check("--register" in sys.argv))
    else:
        while utc_now()<parse_timestamp("2027-01-06T00:00Z"):
            try:
                result = check()
                print(utc_now(),result,flush=True)
                if result["status"]=="measured":
                    break
            except Exception as exc:
                print(utc_now(),type(exc).__name__,flush=True)
                sleep(900)
                continue
            sleep(max(1,(parse_timestamp(result["due"])-utc_now()).total_seconds()+5))
