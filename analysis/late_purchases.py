"""Forward research only. Late secondary purchase reports, no orders."""
from datetime import timedelta
from pathlib import Path
from statistics import mean
from time import sleep
import sys

from analysis.forecast_watch import publish
from analysis.late_target_study import schedule
from analysis.purchase_window import gaps
from finance_ai.afternoon_breadth import load
from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.official_statements import purchase, reports, PURCHASE_POLICY
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

START = parse_timestamp("2026-12-29T05:00:00Z")
POLICY = "1357228ee4312bab92b6a565deb7ff27a459afb21da3a15ffef929fb5ef33ee3"


def select(rows, lower, cutoff):
    last, chosen = {}, {}
    for r in sorted(rows, key=lambda r:(parse_timestamp(r["observed"]),r["url"])):
        seen, pub = parse_timestamp(r["observed"]), parse_timestamp(r["published"])
        s = r["symbol"]
        if not pub or not START <= pub < seen <= cutoff or seen-pub <= timedelta(hours=6):
            continue
        if s in last and seen-last[s] < timedelta(days=7):
            continue
        last[s] = seen
        if seen > lower:
            chosen[s] = digest(r)
    return chosen


def score(day, names, raw):
    prices = {s:daily_prices(raw["daily"][s]) for s in [*names,"SPY"]}
    if any(set(v)!={day["date"]} for v in prices.values()):
        raise ValueError("Unexpected daily prices")
    values = gaps(day,names,raw["minutes"],prices)
    if not names or any(set(v)!={7} for v in values.values()):
        raise ValueError("Expected minute seven for every symbol")
    return mean(v[7] for v in values.values())


def checked_time(broker):
    t = parse_timestamp(broker.clock()["timestamp"])
    if abs((utc_now()-t).total_seconds()) > 30:
        raise ValueError("Clock mismatch")
    return t


def session(folder, day, lower, cutoff, now, write):
    date = day["date"]
    opening = stamp(day,"open")
    deadline = opening-timedelta(minutes=15)
    close = stamp(day,"close")
    call = folder/(date+".call.json")
    result = folder/(date+".result.json")
    if now < cutoff:
        return "future", None
    if not call.exists():
        if now >= deadline:
            return "missed", None
        if not write:
            return "ready", None
        records = select(reports(Settings.from_env().database_path,purchase),lower,cutoff)
        checked = checked_time(clients()[0])
        if not cutoff <= checked < deadline or utc_now() >= deadline:
            raise ValueError("Outside registration window")
        publish(call,dict(date=date,policy=POLICY,checked=checked.isoformat(),records=records))
    data = load(call)
    if (data["date"] != date or data["policy"] != POLICY or
            not cutoff <= parse_timestamp(data["checked"]) < deadline):
        raise ValueError("Wrong call")
    names = sorted(data["records"])
    if not names:
        return "empty", None
    due = close+timedelta(minutes=16)
    if now < due:
        return "pending", None
    if not result.exists():
        if not write:
            return "due", None
        broker, market = clients()
        checked = checked_time(broker)
        if checked < due or market.feed != "sip":
            raise ValueError("Unverified outcome source")
        entry = opening+timedelta(minutes=7)
        symbols = [*names,"SPY"]
        raw = dict(minutes=market.adjusted_minutes_batch(symbols,entry.isoformat(),
                    (entry+timedelta(seconds=59)).isoformat()),
                   daily=market.daily_bars_batch(symbols,date,close.isoformat()))
        publish(result,dict(call=digest(data),checked=checked.isoformat(),raw=raw,
                            gap_pp=score(day,names,raw)))
    saved = load(result)
    if (saved["call"] != digest(data) or not due <= parse_timestamp(saved["checked"]) <= utc_now()
            or saved["gap_pp"] != score(day,names,saved["raw"])):
        raise ValueError("Invalid measurement")
    return "scored", saved["gap_pp"]


def report(root, write=False):
    if POLICY != PURCHASE_POLICY:
        raise ValueError("Changed purchase matcher")
    now, lower = utc_now(), START
    rows = []
    for day, cutoff in schedule(root):
        if cutoff <= START:
            continue
        try:
            state, gap = session(root/"research_runs/late-purchases-v1",day,lower,cutoff,now,write)
        except Exception as exc:
            state, gap = "unverified_"+type(exc).__name__, None
        rows.append(dict(session=day["date"],status=state,gap_pp=gap))
        lower = cutoff
    return rows


def review(root, database):
    """Replay registered receipts and show only reproducible basket scores."""
    rows = report(root)
    folder = root/"research_runs/late-purchases-v1"
    lower, sources, details = START, None, []
    windows = [(day, c) for day,c in schedule(root) if c > START]
    for row, (day, cutoff) in zip(rows, windows, strict=True):
        start, lower = lower, cutoff
        if row["status"] not in ("pending","due","scored","empty"):
            continue
        if sources is None:
            sources = reports(database, purchase)
            lookup = {digest(r):r for r in sources}
        date = day["date"]
        call = load(folder/(date+".call.json"))
        expected = select(sources,start,cutoff)
        if call["records"] != expected or parse_timestamp(call["checked"]) > utc_now():
            row.update(status="receipt mismatch", gap_pp=None)
            continue
        parts = {}
        if row["status"] == "scored":
            saved = load(folder/(date+".result.json"))
            if saved["call"] != digest(call):
                raise ValueError("Changed call")
            parts = {s:score(day,[s],saved["raw"]) for s in expected}
            if abs(mean(parts.values())-row["gap_pp"]) > 1e-10:
                raise ValueError("Component mismatch")
        for symbol, key in sorted(expected.items()):
            r = lookup[key]
            details.append({"Session":date, "Ticker":symbol, "Reported buyer":r["speaker"],
                            "Received UTC":r["observed"], "Registered UTC":call["checked"],
                            "Gap vs SPY (pp)":parts.get(symbol), "Source":r["url"]})
    return rows, details


if __name__ == "__main__":
    while utc_now() < parse_timestamp("2027-02-04T00:00:00Z"):
        rows = report(Path.cwd(), True)
        print(utc_now().isoformat(),len(rows),[r for r in rows if r["status"]!="future"],flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(300)
