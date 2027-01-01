"""Compare disclosure windows with the same stocks after similar recent moves."""
from bisect import bisect_left
from statistics import mean, median

from analysis.berkshire_returns import ROOT, SYMBOLS, clients, disclosures, gap, load, normalize_bars, store, windows

CACHE = ROOT / "controls.json"
UNIVERSE = SYMBOLS + ("DAL",)


def history():
    if not CACHE.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        days = [r["date"] for r in broker.calendar("2023-12-01", "2026-12-18")]
        raw = market.daily_bars_batch(UNIVERSE, days[0], days[-1] + "T23:59:59Z")
        store(CACHE, dict(days=days, raw=raw))
    data = load(CACHE)
    days, bars = normalize_bars(data["raw"], UNIVERSE, "SPY")
    if days != data["days"]:
        raise ValueError("Calendar mismatch")
    return days, bars


def momentum(days, bars, cutoff, symbols):
    """Five close-to-close returns ending strictly before the disclosure day."""
    if cutoff < 6:
        raise ValueError("Insufficient history")

    def ratio(s):
        return bars[s][days[cutoff-1]]["c"] / bars[s][days[cutoff-6]]["c"]

    return 100 * (mean(map(ratio, symbols)) - ratio("SPY"))


def matches(days, bars, cutoff, symbols, count=10):
    # For each proxy filing day, skip that day's bar and enter next session.
    # Even the last control must finish before the event's momentum interval.
    if cutoff < 258:
        raise ValueError("Need a year of history")
    target = momentum(days, bars, cutoff, symbols)
    ranked = sorted((abs(momentum(days, bars, i, symbols) - target), i)
                    for i in range(cutoff-252, cutoff-11))
    selected = []
    for _, i in ranked:
        if all(abs(i-j) >= 5 for j in selected):
            selected.append(i)
            if len(selected) == count:
                return [(days[j+1], days[j+5], symbols) for j in selected]
    raise ValueError("Too few matches")


def main():
    days, bars = history()
    signals = disclosures()
    events = {key: (date, symbols) for date, key, symbols in signals}
    results = []
    for key, status, window in windows(signals, days):
        if status == "overlap":
            continue
        date, symbols = events[key]
        cutoff = bisect_left(days, date)
        if cutoff == len(days) or days[cutoff] != date:
            raise ValueError("Expected a trading-day disclosure")
        move = momentum(days, bars, cutoff, symbols)
        controls = matches(days, bars, cutoff, symbols)
        baseline = mean(gap(bars, w, 10) for w in controls)
        print(date, symbols[0], status, "prior pp", round(move, 3),
              "matched pp", round(baseline, 3))
        if window:
            actual = gap(bars, window, 10)
            results.append((move, actual, actual - baseline, symbols[0]))
    for issuer in sorted({r[3] for r in results}):
        subset = [r for r in results if r[3] != issuer]
        if subset:
            print("excluding", issuer, "mean vs SPY", round(mean(r[1] for r in subset), 3),
                  "mean vs controls", round(mean(r[2] for r in subset), 3))
    for name, group in (("all", results), ("leaders", [r for r in results if r[0] > 0]),
                        ("laggards", [r for r in results if r[0] <= 0])):
        if group:
            residual = [r[2] for r in group]
            print(name, len(group), "mean vs SPY", round(mean(r[1] for r in group), 3),
                  "above controls", sum(x > 0 for x in residual),
                  "mean difference", round(mean(residual), 3),
                  "median difference", round(median(residual), 3))


if __name__ == "__main__":
    main()
