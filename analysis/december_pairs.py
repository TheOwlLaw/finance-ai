"""Fixed DBC versus SPY quote replay, independent of the paper ledger."""
from analysis.dbc_quotes import ROOT, SYMBOLS, capture, clients, read, normalize_bars


def returns(entry, exit_pair, factors, fee):
    return {s: 100 * (exit_pair[s]["bid"] / entry[s]["ask"] * factors[s]
                      * (10000-fee) / (10000+fee) - 1) for s in SYMBOLS}


def main():
    plan = read("config/paper_trial_v1.json")
    broker, market = clients()
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    days = [r["date"] for r in broker.calendar("2026-12-14", "2026-12-22")]
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    ROOT.mkdir(exist_ok=True)
    samples = {}
    for day in days:
        for minute in range(35, 45):
            record = capture(market, day, minute, limits)
            if "quotes" in record:
                samples[day] = record["quotes"]
                print(day, minute, flush=True)
                break
        else:
            print(day, "no eligible sample")
    end = days[-2] + "T23:59:59Z"
    raw = {s: market._bars(s, days[0], end, "1Day", "raw") for s in SYMBOLS}
    adjusted = market.daily_bars_batch(SYMBOLS, days[0], end)
    _, bars = normalize_bars(raw, SYMBOLS, "SPY")
    _, adj = normalize_bars(adjusted, SYMBOLS, "SPY")
    for a, b in zip(days, days[1:]):
        if a not in samples or b not in samples:
            continue
        # Last session has no completed daily bar. Show price only for that pair.
        factors = {s: (adj[s][b]["o"] / bars[s][b]["o"] * bars[s][a]["o"] / adj[s][a]["o"]
                       if b != days[-1] else 1) for s in SYMBOLS}
        moves = returns(samples[a], samples[b], factors, plan["cost_bps_each_fill"])
        print(a, "price only" if b == days[-1] else "adjusted",
              round(moves["DBC"], 3), round(moves["SPY"], 3),
              round(moves["DBC"] - moves["SPY"], 3))


if __name__ == "__main__":
    main()
