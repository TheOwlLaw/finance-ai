"""Research only. Test a prior-month peer filter before five-session holds."""
from pathlib import Path
from statistics import mean
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import normalize_bars

PEERS = ("XLY", "JETS", "IWM")
NAMES = [*PEERS, "SPY"]


def panel():
    path = Path("research_runs/peer-filter-20261228.json")
    if path.exists():
        data = load(path)
    else:
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        calendar = broker.calendar("2016-01-04", "2026-12-28")
        raw = market.daily_bars_batch(NAMES, "2016-01-04", "2026-12-28T21:00:00Z")
        data = dict(raw=raw, days=[r["date"] for r in calendar])
    days, bars = normalize_bars(data["raw"], NAMES, "SPY")
    if days != data["days"] or days[-6] != "2026-12-18" or days[-1] != "2026-12-28":
        raise ValueError("Calendar mismatch")
    if not path.exists():
        store(path, data)
    return days, bars


def peer_window(days, bars, peer, i):
    if i < 21 or i + 5 >= len(days):
        raise ValueError("Incomplete window")
    def moves(symbol):
        prices = bars[symbol]
        past = prices[days[i]]["c"] / prices[days[i-21]]["c"]
        future = prices[days[i+5]]["c"] / prices[days[i+1]]["o"]
        return past, future
    past, future = moves(peer)
    base, benchmark = moves("SPY")
    return 100*(past-base), 100*(future-benchmark)*9990/10010


def timing_gain(sample):
    """Gain over a fixed peer/SPY mix with identical average exposure."""
    weight = mean(x > 0 for x, _ in sample)
    return mean(((x > 0) - weight)*y for x, y in sample)


def main():
    days, bars = panel()
    for peer in PEERS:
        print(peer, "Dec 18 signal and outcome", peer_window(days, bars, peer, len(days)-6))
        for start, end in [("2016", "2021"), ("2021", "2026-12-18")]:
            # Exclude the motivating week and holds spanning the split.
            def windows(offset):
                return [peer_window(days, bars, peer, i)
                      for i in range(len(days)-11-offset, 20, -5)
                      if start <= days[i+1] and days[i+5] < end]
            sample = windows(0)
            gains = [100*timing_gain(windows(k)) for k in range(5)]
            print("Timing bp", [round(v, 2) for v in gains])
            weak = [y for x,y in sample if x <= 0]
            strong = [y for x,y in sample if x > 0]
            print(start, len(weak), len(strong), "weak, strong, filter gain (bp)",
                  *(round(v*100, 2) for v in (mean(weak), mean(strong), -sum(weak)/len(sample))))


if __name__ == "__main__":
    main()
