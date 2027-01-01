"""Reconcile a frozen DBC signal with raw closes and gross cash actions."""
import json
from math import isfinite
from pathlib import Path

from finance_ai.form4_forward import clients
from finance_ai.form4_screen import cache
from finance_ai.insider_experiment import daily_prices
from finance_ai.strategy_experiment import choose_target

ROOT = Path("research_runs/distribution-rank-20261223")


def rank(rows, strategy, dates):
    if len(dates) != 127 or dates != sorted(set(dates)):
        raise ValueError("Expected a full momentum window")
    rates = dict.fromkeys(strategy["symbols"], 0.0)
    seen = set()
    for kind, action in rows["actions"]:
        key = action["id"]
        if not key or key in seen or kind != "cash_dividends":
            raise ValueError("Action requires review")
        seen.add(key)
        if action["symbol"] not in rates:
            raise ValueError("Unexpected symbol")
        day = action["ex_date"]
        if not dates[0] < day <= dates[-1]:
            continue
        rate = float(action["rate"])
        if day not in dates or not isfinite(rate) or rate <= 0 or action.get("special") is not False:
            raise ValueError("Invalid distribution")
        rates[action["symbol"]] += rate
    panels = {name: {} for name in ("raw", "cash", "adjusted")}
    for symbol, cash in rates.items():
        for key in ("raw", "adjusted"):
            bars = daily_prices(rows[key][symbol])
            if sorted(bars) != dates:
                raise ValueError("Incomplete calendar")
            panels[key][symbol] = [bars[d]["c"] for d in dates]
        panels["cash"][symbol] = panels["raw"][symbol].copy()
        panels["cash"][symbol][-1] += cash
    return {k: (choose_target(p, strategy), {s: round(100*(v[-1]/v[0]-1), 3)
                                            for s, v in p.items()}) for k, p in panels.items()}


def main():
    ROOT.mkdir(exist_ok=True)
    def capture():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        dates = [d["date"] for d in broker.calendar("2026-06-25", "2026-12-23")]
        strategy = json.loads(Path("config/paper_trial_v1.json").read_bytes())["strategy"]
        names = strategy["symbols"]
        end = "2026-12-23T21:00:00Z"
        return dict(strategy=strategy, dates=dates,
                    adjusted=market.daily_bars_batch(names, dates[0], end),
                    raw={s: market._bars(s, dates[0], end, "1Day", "raw") for s in names},
                    actions=list(market.corporate_actions(names, "2026-03-27", "2027-03-23")))
    data = cache(ROOT / "panel.json", capture)
    for key, value in rank(data, data["strategy"], data["dates"]).items():
        print(key, value)


if __name__ == "__main__":
    main()
