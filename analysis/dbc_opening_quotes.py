"""Replay first synchronized IEX quote opportunities for the December 28 setup."""
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timedelta
from statistics import mean, median

from analysis.dbc_opening_hold import first, windows, recent, read
from analysis.dbc_quotes import SYMBOLS, adjustment, normalize_bars
from analysis.dbc_seconds import ROOT, NY, clients, collect, combine, load, parse_timestamp, sample, store
from finance_ai.config import Settings
from finance_ai.providers.alpaca_data import AlpacaMarketData


def paired(streams, start, seconds, plan):
    flags = list(combine(*(sample(streams[s], start, seconds, plan["max_quote_age_seconds"],
                                  plan["max_spread_bps"]) for s in SYMBOLS),
                         plan["max_mark_skew_seconds"]))
    stamps = {s: [parse_timestamp(q["t"]) for q in streams[s]] for s in SYMBOLS}
    valid = {}
    for offset, flag in enumerate(flags):
        if flag == "pass":
            now = start + timedelta(seconds=offset)
            valid[offset] = {s: streams[s][bisect_left(stamps[s], now)-1] for s in SYMBOLS}
    return valid, Counter(flags)


def history(plan, rows):
    cfg = Settings.from_env()
    market = AlpacaMarketData(cfg.alpaca_api_key, cfg.alpaca_secret_key, "iex")
    _, sip = clients()
    if sip.feed != "sip":
        raise ValueError("Expected consolidated daily opens")
    dates = sorted({r[k] for r in rows for k in ("entry", "exit_day")})
    ROOT.mkdir(exist_ok=True, parents=True)
    path = ROOT / "opening-raw-sip.json"
    if not path.exists():
        store(path, {s: sip._bars(s, dates[0], dates[-1]+"T23:00:00Z", "1Day", "raw")
                     for s in SYMBOLS})
    _, raw = normalize_bars(load(path), SYMBOLS, "SPY")
    begin = plan["entry_window_start_minutes_after_open"]
    seconds = 60*(plan["entry_window_end_minutes_after_open"]-begin)
    pairs = {}
    for d in dates:
        start = datetime.fromisoformat(d+"T09:30").replace(tzinfo=NY)+timedelta(minutes=begin)
        streams = {s: collect(market, start, seconds, plan["max_quote_age_seconds"], s)
                   for s in SYMBOLS}
        pairs[d], flags = paired(streams, start, seconds, plan)
        missing = [s for s in SYMBOLS if not streams[s]]
        print(d, ("No quotes: " + ", ".join(missing)) if missing else flags, flush=True)
    return raw, pairs


def replay(rows, raw, pairs, fee, interval=1):
    if interval < 1 or not 0 <= fee < 10000:
        raise ValueError("Invalid cadence or fee")
    factor = (10000-fee)/(10000+fee)
    gaps, opens = [], []
    for row in rows:
        a, b = row["entry"], row["exit_day"]
        quotes = [next((q for i,q in sorted(pairs[d].items()) if i % interval == 0), None)
                  for d in (a,b)]
        if None in quotes:
            continue
        adjust = adjustment(raw, a, b, row["moves"])
        gross = {s: quotes[1][s]["bp"]/quotes[0][s]["ap"]*adjust[s]*factor for s in SYMBOLS}
        opens.append(100*factor*(row["moves"]["DBC"]-row["moves"]["SPY"]))
        gaps.append(100*(gross["DBC"]-gross["SPY"]))
    return dict(covered=len(gaps), total=len(rows), wins=sum(g>1e-10 for g in gaps),
                matched_open_pp=round(mean(opens),3) if opens else None,
                mean_pp=round(mean(gaps),3) if gaps else None,
                median_pp=round(median(gaps),3) if gaps else None)


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    rows = list(first(r for r in windows(*recent(strategy), strategy) if r["match"]))
    raw, pairs = history(plan, rows)
    for interval in (1, 60, 87, 159):
        print(interval, replay(rows, raw, pairs, plan["cost_bps_each_fill"], interval))
