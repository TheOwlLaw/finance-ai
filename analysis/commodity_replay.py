"""Read-only comparison with saved decisions. Store subsequent market pulls separately."""
from pathlib import Path
from math import isclose
from analysis import commodity_forward as cf

CACHE = Path("research_runs/commodity-replay-v1")


def replay(days, bars, calls, fee):
    """Rebuild wealth as close/open and overnight factors, without the simulator."""
    if not days or len(days) != len(calls):
        raise ValueError("Expected one prior signal per session")
    result = {}
    cost = fee/10000
    for rule in ("challenger","rotation","spy"):
        held, unlock, wealth = None, 0, 1.
        for i,day in enumerate(days):
            if held:
                wealth *= bars[held][day]["o"]/bars[held][days[i-1]]["c"]
            if i == unlock:
                target = "SPY" if rule=="spy" else calls[i]["rotation" if rule=="rotation" else "confirmed"]
                unlock += 21 if rule=="rotation" or target=="DBC" else 1
                if target != held:
                    if held:
                        wealth *= 1-cost
                    if target:
                        wealth /= 1+cost
                    held = target
            if held:
                wealth *= bars[held][day]["c"]/bars[held][day]["o"]
        result[rule] = wealth*(1-cost if held else 1)-1
    return result


def audit(root, fetch=False):
    status = cf.refresh(read_only_root=root)
    reg = cf.load(cf.FILE)
    calls, rows, market = [], [], None
    for i in range(status["completed"]+1):
        cal = reg["calendar"][:127+i]
        days = [d["date"] for d in cal]
        date = days[-1]
        source = cf.load(root/cf.ROOT/(date+".json")) if i else reg
        path = root/CACHE/(date+".json")
        if not path.exists():
            if not fetch:
                rows.append(dict(session=date,prices="unchecked"))
                calls.append(source["following"] if i else reg["initial"])
                continue
            if market is None:
                market = cf.clients()[1]
            _, bars = cf.prices(market,cal,reg["strategy"])
            path.parent.mkdir(exist_ok=True,parents=True)
            cf.publish(path,dict(pin=cf.PIN,day=date,bars=bars,checked=cf.utc_now().isoformat()))
        saved = cf.load(path)
        bars = saved["bars"]
        if (saved["pin"] != cf.PIN or saved["day"] != date or
                not cf.parse_timestamp(source["observed"]) <= cf.parse_timestamp(saved["checked"]) <= cf.utc_now()
                or any(sorted(bars[s])!=days for s in reg["strategy"]["symbols"]+["HYG","IEI"])):
            raise ValueError("Invalid replay panel")
        original = source["following"] if i else reg["initial"]
        decision = cf.decide(days,bars,reg["strategy"])
        matched = None
        if i:
            matched = all(isclose(value,source["scores"][str(fee)][name],abs_tol=1e-11,rel_tol=0)
                          for fee in cf.PLAN["fees"]
                          for name,value in replay(days[127:],bars,calls,fee).items())
        rows.append(dict(session=date,prices="same" if cf.digest(bars)==source["panel"] else "changed",
                         signal=decision==original,returns=matched))
        calls.append(original)
    return rows


if __name__ == "__main__":
    import sys
    from time import sleep
    watch = "--watch" in sys.argv
    while True:
        try:
            rows = audit(Path.cwd(),True)
            print(cf.utc_now().isoformat(),len(rows),rows[-1],flush=True)
            if len(rows)==cf.PLAN["sessions"]+1:
                break
        except Exception as exc:
            if not watch:
                raise
            print(cf.utc_now().isoformat(),type(exc).__name__,flush=True)
        if not watch or cf.utc_now() >= cf.parse_timestamp("2027-04-02T00:00:00Z"):
            break
        sleep(3600)
