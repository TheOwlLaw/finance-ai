"""Offline missed-window estimate, isolated from order and equity history."""
from datetime import timedelta
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from analysis.dbc_entry_cost import attempts, opportunities
from analysis.dbc_seconds import collect, load, store, NY, clients, read, parse_timestamp
from finance_ai.config import Settings
from finance_ai.leadership_forward import stamp
from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.timeutils import utc_now

SYMBOLS = ("DBC", "SPY")


def estimate(asks, marks, fee):
    if not all(isfinite(marks[s]) and marks[s]>0 for s in SYMBOLS):
        raise ValueError("Invalid final price")
    pairs = attempts(asks["DBC"], asks["SPY"], 87)
    if not pairs:
        return dict(offsets=0)
    moves = [[100*(marks[s]/(row[i+1]*(1+fee/10000))-1) for i,s in enumerate(SYMBOLS)]
             for row in pairs]
    gaps = [a-b for a,b in moves]
    return dict(offsets=len(pairs), first_second=min(r[0] for r in pairs),
                returns=dict(zip(SYMBOLS,map(mean,zip(*moves)))), gap_pp=mean(gaps),
                low_pp=min(gaps), high_pp=max(gaps))


def run(date):
    plan = read("config/paper_trial_v1.json")
    broker, sip = clients()
    day, = broker.calendar(date,date)
    opening, close = stamp(day,"open"), stamp(day,"close")
    if day["date"] != date or sip.feed != "sip" or utc_now()<close+timedelta(minutes=16):
        raise ValueError("Invalid or unfinished session")
    log = Path("logs")/("entry-"+date.replace("-","")+".log")
    pre = json.loads(log.read_text(encoding="utf-8-sig").splitlines()[-1])
    if (pre["status"]!="preflight_passed" or pre["target"]!="DBC" or
            parse_timestamp(pre["next_open"])!=opening or parse_timestamp(pre["checked"])>=opening):
        raise ValueError("No matching pre-open selection")
    settings = Settings.from_env()
    iex = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,"iex")
    start = opening.astimezone(NY)+timedelta(minutes=plan["entry_window_start_minutes_after_open"])
    seconds = 60*(plan["entry_window_end_minutes_after_open"]-plan["entry_window_start_minutes_after_open"])
    last = close-timedelta(minutes=1)
    path = Path("research_runs/missed-window")/(date+".json")
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        bars = {s:sip.minute_bars(s,last.isoformat(),(close-timedelta(seconds=1)).isoformat()) for s in SYMBOLS}
        if any(len(v)!=1 or parse_timestamp(v[0]["t"])!=last for v in bars.values()):
            raise ValueError("Missing final minute")
        store(path,bars)
    bars = load(path)
    marks, asks = {}, {}
    for s in SYMBOLS:
        bar, = bars[s]
        if parse_timestamp(bar["t"])!=last:
            raise ValueError("Wrong mark")
        marks[s] = bar["c"]
        quotes = collect(iex,start,seconds,plan["max_quote_age_seconds"],s)
        asks[s] = opportunities(quotes,start,seconds,plan,5,asks=True)
    return estimate(asks,marks,plan["cost_bps_each_fill"])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sessions", nargs="*", default=["2026-12-24"])
    args = parser.parse_args()
    from datetime import date
    for session in args.sessions:
        print(session, run(date.fromisoformat(session).isoformat()))
