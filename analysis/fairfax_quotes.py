"""Reproduce pre-registration spread checks for the Under Armour study."""
from datetime import datetime
from analysis.form4_midmorning import latest, normalize
from finance_ai.fairfax_report import FUNDS
from finance_ai.form4_forward import clients
from finance_ai.form4_liquidity import inspect
from finance_ai.strategy_experiment import NY


def main():
    broker, market = clients()
    for day in broker.calendar("2026-12-21", "2026-12-28"):
        when = datetime.fromisoformat(day["date"] + "T09:35").replace(tzinfo=NY)
        raw = latest(market, when, [s for s in FUNDS if s != "SPY"])
        quotes = {s: normalize(raw.get(s)) for s in FUNDS}
        print(day["date"], {s: inspect(q, quotes["SPY"]) for s, q in quotes.items()})


if __name__ == "__main__":
    main()
