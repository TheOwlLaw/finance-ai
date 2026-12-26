"""Replay quote age at submission and estimate ask premiums, never fills."""
from bisect import bisect_left
from datetime import datetime, timedelta
from math import isfinite
from statistics import mean

from analysis.dbc_seconds import ROOT, NY, load, read, parse_timestamp


def opportunities(quotes, start, seconds, plan, delay, *, asks=False):
    if not 0 <= delay < seconds:
        raise ValueError("Invalid check delay")
    times = [parse_timestamp(q["t"]) for q in quotes]
    if times != sorted(times):
        raise ValueError("Unsorted quotes")
    result = {}
    for offset in range(seconds-delay):
        now = start + timedelta(seconds=offset)
        index = bisect_left(times, now)-1
        if index < 0 or (now-times[index]).total_seconds()+delay > plan["max_quote_age_seconds"]:
            continue
        bid, ask = quotes[index]["bp"], quotes[index]["ap"]
        if not (isfinite(bid) and isfinite(ask) and 0 < bid <= ask):
            continue
        premium = (ask-bid)*10000/(ask+bid)
        if 2*premium <= plan["max_spread_bps"]:
            result[offset] = ask if asks else premium
    return result


def attempts(left, right, interval):
    first = {}
    for offset in sorted(left.keys() & right.keys()):
        first.setdefault(offset % interval, (offset, left[offset], right[offset]))
    return list(first.values())


def run():
    plan = read("config/paper_trial_v1.json")
    seconds = 60*(plan["entry_window_end_minutes_after_open"]-plan["entry_window_start_minutes_after_open"])
    for delay in (0,5):
        daily = []
        for path in sorted((ROOT/"iex").glob("2026-12-*.json")):
            day = path.stem
            if not "2026-12-14" <= day <= "2026-12-23":
                continue
            start = datetime.fromisoformat(day+"T09:30").replace(tzinfo=NY)
            start += timedelta(minutes=plan["entry_window_start_minutes_after_open"])
            streams = []
            for source in (path, path.with_name("SPY-"+path.name)):
                data = load(source)
                query = data["query"]
                if (query["feed"] != "iex" or parse_timestamp(query["start"]) !=
                        start-timedelta(seconds=plan["max_quote_age_seconds"]) or
                        parse_timestamp(query["end"]) != start+timedelta(seconds=seconds)):
                    raise ValueError("Archive mismatch")
                streams.append(opportunities(data["quotes"],start,seconds,plan,delay))
            common = len(streams[0].keys() & streams[1].keys())
            hits = attempts(*streams,87)
            print(day,delay,common,len(hits))
            daily.append((common,hits))
        if len(daily)!=8:
            raise ValueError("Incomplete calendar")
        matched = [hits for _,hits in daily if hits]
        print("delay",delay,"eligible",sum(n for n,_ in daily),"of",seconds*len(daily),
              "offsets",sum(len(h) for h in matched),"of",87*len(daily))
        if matched:
            print("equal-day mean first check second, DBC and SPY ask premium bp",
                  [mean(mean(h[i] for h in hits) for hits in matched) for i in range(3)])


if __name__ == "__main__":
    run()
