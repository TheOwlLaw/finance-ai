"""Diagnostic sampling only. Never update the paper trial ledger."""
from datetime import datetime, timedelta
from urllib.error import HTTPError

from analysis.dbc_quotes import NY, ROOT, capture, clients, read


def main():
    plan = read("config/paper_trial_v1.json")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    _, market = clients()
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    ROOT.mkdir(exist_ok=True)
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
        moves = {s: 100 * (exit_quotes[s]["bid"] / entry[s]["ask"] - 1)
                 for s in ("DBC", "SPY")}
        print("First observed passing minutes", start, end, "price returns (%)", moves,
              "gap (pp)", moves["DBC"] - moves["SPY"])


if __name__ == "__main__":
    main()
