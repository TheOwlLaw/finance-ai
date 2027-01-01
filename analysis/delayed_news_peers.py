"""Read-only comparison with five fixed peers for the recorded NVDA forecast."""
from statistics import mean
from time import sleep
from analysis import delayed_news as news

PIN = "f31df91f4c5180fcbd3cdd2602be4b96cbd360073fbdeda52c986c5edfac1580"
PEERS = ("AMD","AVGO","INTC","MU","QCOM")


def compare(raw, t, x):
    rows = {s:news.result(raw,s,t,x) for s in ("NVDA",*PEERS)}
    failed = [s for s,r in rows.items() if r["status"]!="measured"]
    if failed:
        return dict(status="unpaired",missing=failed,
                    checks={s:(rows[s]["stage"],rows[s]["reasons"][s]) for s in failed})
    def avg(k):
        return mean(rows[s][k] for s in PEERS)
    stock = rows["NVDA"]
    gap = stock["price_gap_pp"]-avg("price_gap_pp")
    net = stock["stock_net_pp"]-avg("stock_net_pp")
    return dict(status="measured",peer_vs_spy=avg("price_gap_pp"),gap=gap,
                after_costs=net,correct=gap*x>0 if gap and x else None)


def report(root, market=None):
    call, main = news.assessment(root,market)
    record = news.load(root/news.ROOT/"peers.json")
    t = news.parse_timestamp(call["pair"]["trader"])
    start, end = t+50*news.MIN, t+80*news.MIN
    now = news.utc_now()
    if (news.digest(record)!=PIN or record["original"]!=news.PIN
            or tuple(record["peers"])!=PEERS
            or not news.parse_timestamp(call["checked"])<=news.parse_timestamp(record["checked"])<start
            or news.parse_timestamp(record["checked"])>now):
        raise ValueError("Unexpected peer registration")
    bars = {**call["raw"], **record["raw"]}
    x = call["initial_pp"]-mean(news.signal(bars,s,t) for s in PEERS)
    if abs(x-record["relative_pp"])>1e-10:
        raise ValueError("Changed signal")
    if main["status"]!="measured":
        return dict(initial=x,**main)
    base = news.load(root/news.ROOT/("NVDA"+t.strftime("-%Y%m%d-%H%M.json")))["raw"]
    path = root/news.ROOT/"peer-quotes.json"
    if not path.exists():
        if market is None:
            return dict(status="awaiting quotes",initial=x)
        raw = dict(first=news.latest(market,start,PEERS),last=news.latest(market,end,PEERS))
        news.publish(path,dict(pin=PIN,checked=now.isoformat(),raw=raw))
    saved = news.load(path)
    if saved["pin"]!=PIN or not end+16*news.MIN<=news.parse_timestamp(saved["checked"])<=now:
        raise ValueError("Unexpected peer quotes")
    raw = {}
    for key in ("first","last"):
        side = saved["raw"][key]
        if side.get("SPY")!=base[key].get("SPY") or set(side)-set(PEERS)-{"SPY"}:
            raise ValueError("Inconsistent benchmark")
        raw[key] = {**side,**base[key]}
    return dict(initial=x,**compare(raw,t,x))


if __name__=="__main__":
    _,market = news.clients()
    while news.utc_now()<news.parse_timestamp("2026-12-29T21:00Z"):
        try:
            row = report(news.Path.cwd(),market)
            print(news.utc_now(),row,flush=True)
            if row["status"]!="pending":
                break
            sleep(max(1,min(300,(news.parse_timestamp(row["due"])-news.utc_now()).total_seconds())))
        except Exception as exc:
            print(type(exc).__name__,flush=True)
            sleep(120)
