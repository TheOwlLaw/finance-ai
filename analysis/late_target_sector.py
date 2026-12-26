"""Separate sector attribution for delayed analyst calls. No order access."""
from statistics import mean

from analysis import late_targets, late_target_study
from finance_ai.afternoon_breadth import load
from finance_ai.forecast_outcomes import archive, outcome
from finance_ai.form4_forward import clients
from finance_ai.headline_study import SECTORS
from finance_ai.insider_experiment import daily_prices
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now


def compare(raw, basket, day, funds):
    primary = late_targets.score(raw, basket, day)
    growth = {}
    for fund in sorted({SECTORS[s] for s in basket} | {"SPY"}):
        bars = daily_prices(raw[fund] if fund == "SPY" else funds[fund])
        if set(bars) != {day}:
            raise ValueError("Wrong sector session")
        growth[fund] = bars[day]["c"] / bars[day]["o"]
    sector = 100 * mean(growth[SECTORS[s]] - growth["SPY"] for s in basket)
    return dict(spy_pp=primary["net_excess_pp"], sector_minus_spy_pp=sector,
                stock_minus_sector_pp=primary["net_excess_pp"] - sector)


def measure(root, record, basket, day, publish=None):
    path = root/"research_runs/late-target-sector"/(day+".json")
    source = digest([record, {s: SECTORS[s] for s in basket}])
    if not path.exists():
        if publish is None:
            return None
        funds = sorted({SECTORS[s] for s in basket})
        broker, market = clients()
        session, = broker.calendar(day, day)
        if session["date"] != day:
            raise ValueError("Calendar mismatch")
        end = late_targets.stamp(session, "close")
        raw = market.daily_bars_batch(funds, day, end.isoformat())
        compare(record["raw"], basket, day, raw)
        publish(path, dict(source=source, funds=raw))
    saved = load(path)
    if saved["source"] != source:
        raise ValueError("Sector reference changed")
    return compare(record["raw"], basket, day, saved["funds"])


def report(root, publish=None):
    now = utc_now()
    folder = root/"research_runs/late-targets-v1"
    rows = []
    if outcome(root, "targets", now) is not None:
        rows.append((late_targets.DAY, load(archive(root, "targets")), late_targets.BASKET))
    for day, cutoff in late_target_study.schedule(root):
        if late_target_study.session(folder, day, cutoff, now)[0] == "scored":
            date = day["date"]
            rows.append((date, load(folder/(date+".score.json")), sorted(load(folder/(date+".call.json"))["records"])))
    results = []
    for date, record, basket in rows:
        try:
            values = measure(root, record, basket, date, publish)
            status = "scored" if values else "awaiting sector prices"
        except Exception as exc:
            status, values = type(exc).__name__, None
        results.append(dict(session=date, sample="initial" if date == late_targets.DAY else "follow-up",
                            status=status, **(values or {})))
    return results
