"""Registered delayed-quote replay for DAL. No order or account methods."""
from datetime import timedelta
from pathlib import Path
import sys
from time import sleep

from analysis.commodity_forward import publish
from analysis.form4_midmorning import latest, normalize
from finance_ai.afternoon_breadth import load
from finance_ai.dal_report import PIN as DAL_PIN
from finance_ai.form4_forward import clients
from finance_ai.form4_liquidity import inspect
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

ROOT = Path("research_runs/dal-window-v1")
FILE = Path(__file__).with_name("dal_window_registration.json")
PIN = "22c02ff7a2c37ab789e980c15fcbbd46bbe2996621d05efe06b77da9b8264e98"
PLAN = dict(source=DAL_PIN, orders=False, feed="sip", tickers=["DAL","JETS","SPY"],
            minutes=list(range(5,15)), max_age=15, max_spread_bp=15, skew_to_spy=5,
            delay_seconds=5, exit_minutes_before_close=5, costs=[10,50],
            rule="First passing minute only. Require a fresh post-signal quote on each leg five seconds later. "
                 "Cross asks to fifth-session bids. DAL must beat JETS and SPY after 50 bp per DAL fill and 10 bp per benchmark fill.")


def calendar():
    source = load(FILE.with_name("dal_owner_registration.json"))
    if digest(source) != DAL_PIN:
        raise ValueError("DAL registration mismatch")
    return source["calendar"]


def register():
    days = calendar()
    broker, _ = clients()
    if broker.calendar(days[0]["date"],days[-1]["date"]) != days:
        raise ValueError("Calendar mismatch")
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((now-clock).total_seconds()) > 30 or max(now,clock) >= stamp(days[0],"open"):
        raise ValueError("Registration closed")
    data = dict(plan=PLAN, observed=now.isoformat(), calendar=digest(days))
    publish(FILE,data)
    print(digest(load(FILE)))


def valid(point, when, after=None):
    for s in PLAN["tickers"]:
        q = point[s]
        if not inspect(q,point["SPY"])[1]:
            return False
        t = parse_timestamp(q["time"])
        if not 0 < (when-t).total_seconds() <= PLAN["max_age"] or (after and t <= after):
            return False
    return True


def replay(days, now, sample):
    opening = stamp(days[0],"open")
    delay = timedelta(minutes=16)
    for minute in PLAN["minutes"]:
        when = opening + timedelta(minutes=minute)
        if when + delay > now:
            return dict(status="waiting")
        signal = sample(when)
        if valid(signal,when):
            break
    else:
        return dict(status="no eligible minute")
    confirm = when + timedelta(seconds=PLAN["delay_seconds"])
    if confirm + delay > now:
        return dict(status="waiting")
    entry = sample(confirm)
    if not valid(entry,confirm,when):
        return dict(status="confirmation failed", minute=minute)
    end = stamp(days[-1],"close") - timedelta(minutes=PLAN["exit_minutes_before_close"])
    if now < end + delay:
        return dict(status="entered",minute=minute)
    exit_quotes = sample(end)
    if not valid(exit_quotes,end):
        return dict(status="exit unavailable",minute=minute)
    def net(s, fee):
        return exit_quotes[s]["bid"]/entry[s]["ask"]*(10000-fee)/(10000+fee)-1
    gaps = {str(fee): {s: net("DAL",fee)-net(s,10) for s in ("JETS","SPY")} for fee in PLAN["costs"]}
    return dict(status="complete", minute=minute, excess=gaps, passed=min(gaps["50"].values())>0)


def refresh(rehearse=False):
    reg = load(FILE)
    days = calendar()
    if (digest(reg)!=PIN or reg["plan"]!=PLAN or reg["calendar"]!=digest(days)
            or parse_timestamp(reg["observed"])>=stamp(days[0],"open")):
        raise ValueError("Plan mismatch")
    now = utc_now()
    if not rehearse and now < stamp(days[0],"open")+timedelta(minutes=21):
        return dict(status="waiting")
    broker, market = clients()
    if broker.calendar(days[0]["date"],days[-1]["date"]) != days:
        raise ValueError("Calendar changed")
    clock = parse_timestamp(broker.clock()["timestamp"])
    if abs((clock-utc_now()).total_seconds())>30:
        raise ValueError("Clock mismatch")
    now = min(now,clock)
    folder = ROOT / ("rehearsal" if rehearse else "study")
    folder.mkdir(exist_ok=True,parents=True)

    def sample(when):
        path = folder/when.strftime("%Y%m%d-%H%M%S.json")
        if not path.exists():
            raw = latest(market,when,["DAL","JETS"])
            quotes = {s:normalize(raw.get(s)) for s in PLAN["tickers"]}
            publish(path,dict(pin=PIN,when=when.isoformat(),quotes=quotes,observed=utc_now().isoformat()))
        point = load(path)
        if point["pin"]!=PIN or point["when"]!=when.isoformat():
            raise ValueError("Quote mismatch")
        return point["quotes"]

    if rehearse:
        for day in broker.calendar("2026-12-14","2026-12-18"):
            print(day["date"], replay([day],stamp(day,"open")+timedelta(hours=1),sample),flush=True)
        return
    result = replay(days,now,sample)
    if result["status"]!="waiting":
        path = folder/("entry.json" if result["status"]=="entered" else "final.json")
        if not path.exists():
            publish(path,dict(pin=PIN,result=result))
        if load(path)!=dict(pin=PIN,result=result):
            raise ValueError("Outcome mismatch")
    return result


if __name__ == "__main__":
    while True:
        try:
            result = refresh("--rehearse" in sys.argv)
            print(utc_now().isoformat(),result,flush=True)
            if not result or result["status"] not in ("waiting","entered"):
                break
        except Exception as error:
            if "--watch" not in sys.argv:
                raise
            print(utc_now().isoformat(),type(error).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
