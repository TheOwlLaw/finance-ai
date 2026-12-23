"""One pre-open, research-only forecast with one extra session of input lag."""
import json
from pathlib import Path

from analysis.downside_leadership import adjusted
from finance_ai.form4_forward import clients
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import evaluate, stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

ROOT = Path("research_runs/downside-dec24")
PIN = Path(__file__).with_name("downside_dec24.json")
FUNDS = ("QQQ", "SPY")


def score(days, prices, bps):
    def net(s):
        return prices[s][days[-1]]["c"] / prices[s][days[0]]["o"] * (10000-bps)/(10000+bps)-1
    returns = {s: net(s) for s in FUNDS}
    return dict(returns=returns, spy_minus_qqq=returns["SPY"]-returns["QQQ"])


def run():
    broker, market = clients()
    calendar = broker.calendar("2026-12-24", "2027-01-26")
    now = parse_timestamp(broker.clock()["timestamp"])
    if abs((utc_now()-now).total_seconds()) > 30:
        raise ValueError("Clock mismatch")
    if PIN.exists():
        record = json.loads(PIN.read_bytes())
        if digest(record["payload"]) != record["sha"]:
            raise ValueError("Invalid forecast")
        plan = record["payload"]["plan"]
        if json.loads((ROOT/"registration.json").read_bytes()) != record:
            raise ValueError("Registration mismatch")
    else:
        if now >= stamp(calendar[0], "open"):
            raise ValueError("Too late to register")
        days = [d["date"] for d in broker.calendar("2026-02-01", "2026-12-22")][-190:]
        raw = market.daily_bars_batch(FUNDS, days[0], days[-1]+"T23:59:59Z")
        prices = {s: daily_prices(raw[s]) for s in FUNDS}
        if any(sorted(p) != days for p in prices.values()):
            raise ValueError("Missing history")
        pick, surprise = adjusted(days, prices, 189)
        if pick != "SPY":
            raise ValueError("Forecast changed")
        plan = dict(first="2026-12-24", last="2027-01-26", sessions=21, orders=False,
                    feed="sip", bps=10, pick=pick, benchmark="QQQ", surprise=surprise,
                    through=days[-1], history=digest(raw))
        ROOT.mkdir(parents=True, exist_ok=True)
        with (ROOT/"history.json").open("x") as stream:
            json.dump(raw, stream)
        now = parse_timestamp(broker.clock()["timestamp"])
    if digest(json.loads((ROOT/"history.json").read_bytes())) != plan["history"]:
        raise ValueError("History changed")
    result = evaluate(plan, calendar, ROOT, market, now, funds=FUNDS, score=score)
    if not PIN.exists():
        with PIN.open("x") as stream:
            json.dump(json.loads((ROOT/"registration.json").read_bytes()), stream, indent=2)
    return result


if __name__ == "__main__":
    print(run())
