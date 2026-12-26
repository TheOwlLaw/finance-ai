"""Diagnostic sampling only. Never update the paper trial ledger."""
from datetime import datetime, timedelta
from urllib.error import HTTPError

from analysis.dbc_quotes import NY, ROOT, capture, clients, read


from finance_ai.strategy_experiment import choose_target, normalize_bars


def reconstruct(broker, market, plan):
    strategy = plan["strategy"]
    symbols = strategy["symbols"]
    days = [r["date"] for r in broker.calendar("2026-05-01", "2026-12-18")][-127:]
    if len(days) != 127 or days[-1] != "2026-12-18" or days != sorted(set(days)):
        raise ValueError("Incomplete decision calendar")
    raw = market.daily_bars_batch(symbols, days[0], days[-1] + "T23:59:59Z")
    dates, prices = normalize_bars(raw, symbols, plan["benchmark"])
    if dates != days:
        raise ValueError("Unexpected history")
    history = {s: [prices[s][d]["c"] for d in days] for s in symbols}
    return choose_target(history, strategy)


def main():
    plan = read("config/paper_trial_v1.json")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    broker, market = clients()
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    ROOT.mkdir(exist_ok=True)
    target = reconstruct(broker, market, plan)
    print("Reconstructed December 21 target", target, flush=True)
    if target != "DBC":
        raise ValueError("DBC comparison does not match reconstructed target")
    first = {}
    for day in ("2026-12-21", "2026-12-22"):
        for minute in range(35, 45):
            when = datetime.fromisoformat(f"{day}T09:{minute}").replace(tzinfo=NY)
            if datetime.now(NY) < when + timedelta(minutes=16):
                print(day, minute, "deferred")
                continue
            try:
                result = capture(market, day, minute, limits)
            except HTTPError as exc:
                if exc.code != 403:
                    raise
                print(day, minute, "access denied")
                continue
            print(day, minute, result.get("error", "passed"))
            if "quotes" in result:
                first.setdefault(day, (minute, result["quotes"]))
    if len(first) == 2:
        (start, entry), (end, exit_quotes) = first.values()
        cost = plan["cost_bps_each_fill"] / 10000
        moves = {s: 100 * (exit_quotes[s]["bid"] / entry[s]["ask"] * (1-cost)/(1+cost) - 1)
                 for s in ("DBC", "SPY")}
        print("First observed passing minutes", start, end, "modeled net returns (%)", moves,
              "gap (pp)", moves["DBC"] - moves["SPY"])


if __name__ == "__main__":
    main()
