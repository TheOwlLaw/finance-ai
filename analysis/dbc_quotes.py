"""Replay the five DBC-only historical matches using opening-window quotes."""
from datetime import datetime
from pathlib import Path
from statistics import median

from analysis.dbc_context import events, nonoverlapping, panel, read
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.inventory_quotes import MissingQuote, boundary
from finance_ai.strategy_experiment import NY, normalize_bars

ROOT = Path("research_runs/dbc-context-quotes")
SYMBOLS = ("DBC", "SPY")


def gap(first, last, factors, stress=0):
    def gross(s):
        fee = stress / 10000 if s == "DBC" else 0
        return last[s]["bid"] / first[s]["ask"] * factors[s] * (1-fee) / (1+fee)
    return 100 * (gross("DBC") - gross("SPY"))


def capture(market, day, minute, limits):
    when = datetime.fromisoformat(f"{day}T09:{minute}").replace(tzinfo=NY)
    path = ROOT / f"{day}-{minute}.json"
    if not path.exists():
        try:
            data = dict(quotes=boundary(market, when, limits, SYMBOLS))
        except MissingQuote as exc:
            data = dict(error=str(exc))
        store(path, dict(time=when.isoformat(), limits=limits, **data))
    data = load(path)
    if data["time"] != when.isoformat() or data["limits"] != limits:
        raise ValueError("Quote archive changed")
    return data


def adjustment(raw, start, end, moves):
    return {s: moves[s] * raw[s][start]["o"] / raw[s][end]["o"] for s in SYMBOLS}


def main():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days, bars, checksum = panel(Path("research_runs/dollar-filter-v1"), strategy["symbols"])
    sample = list(nonoverlapping(r for r in events(days, bars, strategy) if r[0] == "sole positive"))
    _, market = clients()
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    ROOT.mkdir(exist_ok=True)
    path = ROOT / "raw.json"
    if not path.exists():
        raw = {s: market._bars(s, sample[0][1], sample[-1][2]+"T23:00:00Z", "1Day", "raw")
               for s in SYMBOLS}
        store(path, dict(raw=raw, panel=checksum))
    data = load(path)
    if data["panel"] != checksum:
        raise ValueError("Panel changed")
    _, raw = normalize_bars(data["raw"], SYMBOLS, "SPY")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"], max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    times = (35, 40, 44)
    for minute in times:
        scores = []
        for _, start, end, moves in sample:
            first, last = [capture(market, d, minute, limits) for d in (start, end)]
            if "error" in first or "error" in last:
                print(minute, start, first.get("error"), last.get("error"), flush=True)
                continue
            factors = adjustment(raw, start, end, moves)
            scores.append([gap(first["quotes"], last["quotes"], factors, fee) for fee in (0, 20)])
            print(minute, start, [round(x, 3) for x in scores[-1]], flush=True)
        for values in zip(*scores):
            print("summary", minute, sum(v > 0 for v in values), len(values), round(median(values), 3))


    worst = []
    for _, start, end, moves in sample:
        factors = adjustment(raw, start, end, moves)
        entries = [capture(market, start, m, limits) for m in times]
        exits = [capture(market, end, m, limits) for m in times]
        if any("error" in q for q in entries + exits):
            print("Incomplete grid", start)
            continue
        worst.append(min(gap(a["quotes"], b["quotes"], factors, 20) for a in entries for b in exits))
    if worst:
        print("Worst timing with stress", [round(x, 3) for x in worst], round(median(worst), 3))


if __name__ == "__main__":
    main()
