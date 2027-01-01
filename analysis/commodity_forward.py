"""Frozen 63-session commodity challenger. Market data only."""
from datetime import timedelta
from pathlib import Path
import sys
import os
from uuid import uuid4
from time import sleep

from analysis.commodity_switch import choices
from analysis.weekly_credit import signal, simulate, read
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import choose_target, digest, normalize_bars
from finance_ai.timeutils import utc_now, parse_timestamp

FILE = Path(__file__).with_name("commodity_registration.json")
ROOT = Path("research_runs/commodity-forward-v1")
PIN = "70361fe235b813aec04bf4771520a5192713c5c3dbf13ae30c8d389f14146e7d"
PLAN = dict(first="2026-12-21", sessions=63, hold=21, fees=[10, 30], feed="sip", orders=False,
            rule="SPY unless positive DBC leads 126 sessions, SPY nonpositive and five-session HYG/IEI nonnegative. Hold DBC 21 sessions before reconsidering.",
            test="Exceed SPY and 21-session rotation at both costs after 63 sessions. Adjusted next open through final close. Report late decisions.")


def decide(days, bars, strategy):
    history = {s: [bars[s][d]["c"] for d in days] for s in strategy["symbols"]}
    pick = choose_target(history, strategy)
    equity, credit = signal(days, bars, len(days)-1)
    return dict(choices(pick, equity, credit), equity=equity, credit=credit)


def prices(market, calendar, strategy):
    names = strategy["symbols"] + ["HYG", "IEI"]
    dates = [d["date"] for d in calendar]
    if market.feed != "sip":
        raise ValueError("Unexpected feed")
    raw = market.daily_bars_batch(names, dates[0], stamp(calendar[-1], "close").isoformat())
    days, bars = normalize_bars(raw, names, "SPY")
    if days != dates or any(sorted(bars[s]) != dates for s in names):
        raise ValueError("Incomplete panel")
    return days, bars


def register():
    broker, market = clients()
    strategy = read("config/paper_trial_v1.json")["strategy"]
    cal = broker.calendar("2026-05-01", "2027-04-30")
    i = [d["date"] for d in cal].index(PLAN["first"])
    cal = cal[i-127:i+63]
    if len(cal) != 190 or cal[126]["date"] != "2026-12-18":
        raise ValueError("Unexpected history")
    days, bars = prices(market, cal[:127], strategy)
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((now-clock).total_seconds()) > 30 or not stamp(cal[126],"close") < now < stamp(cal[127],"open"):
        raise ValueError("Invalid registration time")
    record = dict(plan=PLAN, strategy=strategy, calendar=cal, observed=now.isoformat(),
                  initial=decide(days,bars,strategy), panel=digest(bars))
    store(FILE, record)
    print(digest(record), record["initial"], cal[-1]["date"])


def schedules(days, calls):
    if len(calls) < len(days) or not days:
        raise ValueError("Missing calls")
    rotation, switch = {}, {}
    unlock = 0
    for i, d in enumerate(days):
        if i % PLAN["hold"] == 0:
            rotation[d] = (calls[i]["rotation"], False)
        if i >= unlock:
            target = calls[i]["confirmed"]
            switch[d] = (target, False)
            if target == "DBC":
                unlock = i + PLAN["hold"]
    return rotation, switch


def score(days, bars, calls):
    rotation, switch = schedules(days, calls)
    results = {}
    for fee in PLAN["fees"]:
        base = simulate(days, bars, rotation, fee)
        challenger = simulate(days, bars, switch, fee)["base"]
        results[str(fee)] = dict(rotation=base["base"]["net"], spy=base["spy"]["net"],
                                 challenger=challenger["net"])
    return results


def publish(path, record):
    """Expose only complete records and never replace an earlier observation."""
    temp = path.with_suffix("." + uuid4().hex + ".tmp")
    try:
        store(temp, record)
        with temp.open("r+b") as stream:
            os.fsync(stream.fileno())
        if load(temp) != record:
            raise ValueError("Staged record mismatch")
        try:
            if os.name == "nt":
                os.rename(temp, path)  # Windows rename refuses an existing destination.
            else:
                os.link(temp, path)
        except FileExistsError:
            # A concurrent writer won. The caller validates the archived winner.
            pass
    finally:
        temp.unlink(missing_ok=True)


def refresh(*, read_only_root=None):
    archive = ROOT if read_only_root is None else Path(read_only_root) / ROOT
    reg = load(FILE)
    if digest(reg) != PIN or reg["plan"] != PLAN:
        raise ValueError("Registration changed")
    cal = reg["calendar"]
    trial = cal[127:]
    calls = [reg["initial"]]
    late = []
    previous = parse_timestamp(reg["observed"])
    if read_only_root is None:
        archive.mkdir(parents=True, exist_ok=True)
    now = utc_now()
    market = None
    result = dict(status="waiting", first=calls[0]["confirmed"], through=None)
    for i, session in enumerate(trial):
        cutoff = stamp(session,"close") + timedelta(minutes=30)
        if now < cutoff:
            break
        path = archive / (session["date"]+".json")
        if not path.exists():
            if any((archive / (later["date"]+".json")).exists() for later in trial[i+1:]):
                raise ValueError("Gap in saved session history")
            if read_only_root is not None:
                result["missing_since"] = session["date"]
                break
            if market is None:
                broker, market = clients()
                clock = parse_timestamp(broker.clock()["timestamp"])
                if abs((clock-utc_now()).total_seconds()) > 30 or clock < cutoff:
                    raise ValueError("Clock mismatch")
                if broker.calendar(cal[0]["date"],cal[-1]["date"]) != cal:
                    raise ValueError("Calendar changed")
            days, bars = prices(market, cal[:128+i], reg["strategy"])
            record = dict(pin=PIN, day=session["date"], panel=digest(bars),
                          scores=score(days[127:],bars,calls), prior=digest(calls),
                          following=decide(days,bars,reg["strategy"]), observed=utc_now().isoformat())
            publish(path, record)
        record = load(path)
        observed = parse_timestamp(record["observed"])
        if (record["pin"] != PIN or record["day"] != session["date"] or
                record["prior"] != digest(calls) or observed < cutoff or observed < previous or observed > utc_now()):
            raise ValueError("Archive mismatch")
        previous = observed
        calls.append(record["following"])
        if i+1 < len(trial) and observed >= stamp(trial[i+1],"open"):
            late.append(trial[i+1]["date"])
        result = dict(status="tracking", through=record["day"], late_inputs=list(late), scores=record["scores"])
    if late:
        known = [r["date"] for r in trial[:len(calls)]]
        rotation, switch = schedules(known, calls)
        result["late_reviews"] = {
            "rotation": [d for d in late if d in rotation],
            "challenger": [d for d in late if d in switch],
        }
    if len(calls) == len(trial)+1:
        result.update(status="complete", passed=not late and all(
            r["challenger"] > max(r["spy"],r["rotation"]) for r in result["scores"].values()))
    result.update(completed=len(calls)-1, total=len(trial), start=trial[0]["date"],
                  end=trial[-1]["date"], initial=reg["initial"]["confirmed"])
    pending = result["completed"]
    if pending + 1 < len(trial):
        ready = stamp(trial[pending], "close") + timedelta(minutes=30)
        deadline = stamp(trial[pending + 1], "open")
        result["collection"] = dict(
            ready=ready.strftime("%Y-%m-%d %H:%M"),
            before=deadline.strftime("%Y-%m-%d %H:%M"),
            overdue=now >= deadline,
        )
    return result


if __name__ == "__main__":
    while True:
        try:
            data = refresh()
            print(utc_now().isoformat(), data, flush=True)
            if data["status"] == "complete":
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
