"""Validate historical quote pairs and measure raw ask-to-bid changes."""
from datetime import timedelta
from math import isfinite

from .form4_liquidity import inspect
from .timeutils import parse_timestamp


def measure(first, last, symbols):
    target = symbols[0]
    failed = [(side, s) for side, point in (("entry", first), ("exit", last))
              for s in symbols if not inspect(point[s], point["SPY"])[1]]
    if any("error" in p[s] for p in (first, last) for s in symbols):
        return dict(status="missing", failed=failed)
    net = {s: last[s]["bid"]/first[s]["ask"]-1 for s in symbols}
    def mid(q):
        return (q["bid"]+q["ask"])/2
    midpoint = {s: mid(last[s])/mid(first[s])-1 for s in symbols}
    excess = {s: net[target]-net[s] for s in symbols[1:]}
    return dict(status="complete", failed=failed, returns=net, midpoint=midpoint,
                excess=excess, beat_both=min(excess.values()) > 0,
                passed=not failed and min(excess.values()) > 0)


def validate(data, when, now, symbols):
    observed = parse_timestamp(data["observed"])
    quotes = data["quotes"]
    if (data["when"] != when.isoformat() or data["feed"] != "sip"
            or not when + timedelta(minutes=16) <= observed <= now
            or set(quotes) != set(symbols)):
        raise ValueError("Wrong quote archive")
    for q in quotes.values():
        if q == {"error": "unavailable"}:
            continue
        if ("error" in q or not 0 < q["bid"] <= q["ask"] or not isfinite(q["ask"])
                or not when - timedelta(seconds=15) <= parse_timestamp(q["time"]) < when):
            raise ValueError("Invalid quote")
    return quotes
