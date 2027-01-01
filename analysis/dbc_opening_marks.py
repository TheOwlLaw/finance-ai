"""Compare opening positions at a validated midpoint before any rotation."""
from math import floor
from statistics import mean

from analysis.dbc_opening_quotes import SYMBOLS, adjustment, first, history, read, recent, windows
from analysis.leader_lag import calls


def mark(plan, row, raw, pairs):
    a, b = row["entry"], row["exit_day"]
    if not pairs[a] or not pairs[b]:
        return None
    entry, end = (pairs[d][min(pairs[d])] for d in (a,b))
    capital = plan["initial_cash_each_leg"]
    fee = plan["cost_bps_each_fill"]/10000
    amount = floor(min(capital/(1+fee), plan["max_buy_notional"])*100)/100
    factors = adjustment(raw, a, b, row["moves"])
    # Equal residual cash and entry fees cancel in the difference.
    gross = {s: (end[s]["bp"]+end[s]["ap"])/2/entry[s]["ap"]*factors[s] for s in SYMBOLS}
    return 100*amount/capital*(gross["DBC"]-gross["SPY"])


def delayed(row, next_day, bars):
    a = row["entry"]
    return dict(entry=a, exit_day=next_day,
                moves={s:bars[s][next_day]["o"]/bars[s][a]["o"] for s in SYMBOLS})


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days, bars = recent(strategy)
    picks = dict(calls(days, bars, strategy))
    rows = list(first(r for r in windows(days, bars, strategy) if r["match"]))
    # Only the previously observed spread failure has an entry and no valid mark.
    blocked, = [r for r in rows if r["exit_day"] == "2022-05-05"]
    retry = delayed(blocked, days[days.index(blocked["exit_day"])+1], bars)
    raw, pairs = history(plan, rows+[retry])
    values = []
    for row in rows:
        value = mark(plan, row, raw, pairs)
        print(row["entry"], row["exit_day"], picks[row["exit_day"]][0], value)
        if value is not None:
            values.append(value)
    print("Scheduled marks", len(values), sum(v>0 for v in values), mean(values) if values else None)
    if pairs[blocked["entry"]] and not pairs[blocked["exit_day"]]:
        end = retry["exit_day"]
        print("Next session", end, picks[end][0], min(pairs[end], default=None),
              mark(plan, retry, raw, pairs))
