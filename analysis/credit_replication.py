"""One fixed replication, overlapping the earlier commodity study. No orders."""
from pathlib import Path
from datetime import timedelta
from time import sleep
import sys
from analysis import commodity_forward as cf
from analysis.commodity_replay import replay

FILE = Path(__file__).with_name("credit_replication.json")
ROOT = Path("research_runs/credit-replication-20261229")
PLAN = dict(cf.PLAN,first="2026-12-29",timing="Every signal must be observed before its following open, even during holds.")
PIN = "c1c8a02a55a10788c08e83634a69a1519289a0fbdb704b389a0192d2cb5efa43"


def register():
    if FILE.exists():
        raise ValueError("Already registered")
    b,m = cf.clients()
    strategy = cf.read("config/paper_trial_v1.json")["strategy"]
    cal = b.calendar("2026-05-01","2027-04-30")
    i = [d["date"] for d in cal].index(PLAN["first"])
    cal = cal[i-127:i+63]
    if len(cal)!=190 or cal[126]["date"]!="2026-12-28":
        raise ValueError("Wrong sessions")
    days,bars = cf.prices(m,cal[:127],strategy)
    clock = cf.parse_timestamp(b.clock()["timestamp"])
    now = cf.utc_now()
    if (abs((clock-now).total_seconds())>30 or min(clock,now)<cf.stamp(cal[126],"close")+timedelta(minutes=30)
            or max(clock,now)>=cf.stamp(cal[127],"open")):
        raise ValueError("Registration window closed")
    initial = cf.decide(days,bars,strategy)
    reg = dict(plan=PLAN,calendar=cal,strategy=strategy,initial=initial,panel=cf.digest(bars),observed=now.isoformat())
    ROOT.mkdir(exist_ok=True,parents=True)
    cf.publish(ROOT/"initial.json",dict(bars=bars))
    if cf.load(ROOT/"initial.json")["bars"]!=bars:
        raise ValueError("Initial prices changed")
    cf.publish(FILE,reg)
    print(cf.digest(cf.load(FILE)),initial,cal[-1]["date"])


def refresh(root, write=False):
    reg = cf.load(FILE)
    if cf.digest(reg)!=PIN or reg["plan"]!=PLAN:
        raise ValueError("Changed registration")
    folder = root/ROOT
    calendar = reg["calendar"]
    trial = calendar[127:]
    observed = cf.parse_timestamp(reg["observed"])
    initial = cf.load(folder/"initial.json")["bars"]
    days = [d["date"] for d in calendar]
    if (cf.digest(initial)!=reg["panel"] or cf.decide(days[:127],initial,reg["strategy"])!=reg["initial"]
            or observed>=cf.stamp(trial[0],"open") or observed>cf.utc_now()):
        raise ValueError("Unverified initial call")
    calls = [reg["initial"]]
    late, scores = [], {}
    market = None
    for i,day in enumerate(trial):
        due = cf.stamp(day,"close")+timedelta(minutes=30)
        path = folder/(day["date"]+".json")
        if cf.utc_now()<due:
            break
        if not path.exists():
            if not write:
                break
            if market is None:
                broker,market = cf.clients()
                if broker.calendar(days[0],days[-1])!=calendar:
                    raise ValueError("Changed calendar")
            _,bars = cf.prices(market,calendar[:128+i],reg["strategy"])
            clock = cf.parse_timestamp(broker.clock()["timestamp"])
            now = cf.utc_now()
            if clock<due or abs((clock-now).total_seconds())>30:
                raise ValueError("Clock mismatch")
            cf.publish(path,dict(pin=PIN,prior=cf.digest(calls),day=day["date"],
                       observed=max(clock,now).isoformat(),bars=bars,
                       following=cf.decide(days[:128+i],bars,reg["strategy"])))
        saved = cf.load(path)
        bars = saved["bars"]
        checked = cf.parse_timestamp(saved["observed"])
        if (saved["pin"]!=PIN or saved["day"]!=day["date"] or saved["prior"]!=cf.digest(calls)
                or not max(due,observed)<=checked<=cf.utc_now()+timedelta(seconds=30)
                or any(sorted(bars[s])!=days[:128+i] for s in initial)
                or cf.decide(days[:128+i],bars,reg["strategy"])!=saved["following"]):
            raise ValueError("Evidence mismatch")
        observed = checked
        if i+1<len(trial) and checked>=cf.stamp(trial[i+1],"open"):
            late.append(trial[i+1]["date"])
        calls.append(saved["following"])
    n = len(calls)-1
    if n:
        scores = {str(f):replay(days[127:127+n],bars,calls[:-1],f) for f in PLAN["fees"]}
    if n+1<len(trial) and cf.utc_now()>=cf.stamp(trial[n+1],"open"):
        late.append(trial[n+1]["date"])
    passed = None if n<len(trial) else not late and all(
        v["challenger"]>max(v["rotation"],v["spy"]) for v in scores.values())
    return dict(completed=n,late=late,initial=calls[0]["confirmed"],rotation=calls[0]["rotation"],
                through=days[126+n],scores=scores,passed=passed)


if __name__ == "__main__":
    while True:
        try:
            data = refresh(Path.cwd(),True)
            print(cf.utc_now().isoformat(),data,flush=True)
            if data["passed"] is not None:
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(cf.utc_now().isoformat(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv or cf.utc_now()>=cf.parse_timestamp("2027-04-07T00:00:00Z"):
            break
        sleep(900)
