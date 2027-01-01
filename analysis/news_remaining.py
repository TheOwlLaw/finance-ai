"""Forward-only continuation calls for remaining matched December 29 stories."""
from pathlib import Path
from time import sleep
from analysis import delayed_news as n
from analysis.tagged_outcome import CLOSE

START = n.parse_timestamp("2026-12-29T16:00Z")
ROOT = n.ROOT/"remaining"


def decide(root, symbol, pair, now, sources=None, *, begin=START, finish=CLOSE, study_gaps=False):
    t = n.parse_timestamp(pair["trader"])
    ready, entry, end = (t+i*n.MIN for i in (22,50,80))
    if t<begin or end>=finish:
        return None
    path = root/ROOT/(symbol+".json")
    row = {"Ticker":symbol,"Start UTC":entry.strftime("%H:%M"),"End UTC":end.strftime("%H:%M")}
    evidence = path.with_suffix(".missing")
    if not path.exists() and sources and ready<=now<entry:
        broker,market = sources
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        bars = market.adjusted_minutes_batch([symbol,"SPY"],t.isoformat(),(t+5*n.MIN).isoformat())
        expected = [t+i*n.MIN for i in range(6)]
        for name in (symbol,"SPY"):
            actual = [n.parse_timestamp(b["t"]) for b in bars[name]]
            missing = [v.strftime("%H:%M") for v in expected if v not in actual]
            if missing:
                reason = f"Missing {name} minute data at {', '.join(missing)} UTC"
                if not evidence.exists():
                    n.publish(evidence,dict(pair=pair,reason=reason))
                if not study_gaps:
                    return dict(row,Status=reason)
                break
        else:
            missing = []
        if missing:
            from analysis.news_endpoints import signal
            try:
                x = signal(bars,symbol,t)
            except ValueError:
                return dict(row,Status=reason)
            path = path.with_suffix(".endpoints")
        else:
            x = n.signal(bars,symbol,t)
        if not path.exists():
            checked = n.parse_timestamp(broker.clock()["timestamp"])
            now = n.utc_now()
            if (abs((now-checked).total_seconds())>30 or not ready<=checked<entry
                    or not ready<=now<entry):
                raise ValueError("Invalid decision time")
            n.publish(path,dict(pair=pair,symbol=symbol,bars=bars,checked=checked.isoformat(),
                                recorded=now.isoformat(),pick=symbol if x>0 else "SPY"))
    alternate = path.with_suffix(".endpoints")
    if study_gaps and not path.exists() and alternate.exists():
        path = alternate
    if not path.exists():
        if evidence.exists():
            saved = n.load(evidence)
            if saved["pair"]!=pair:
                raise ValueError("Changed receipt")
            prefix = "Missed · " if now>=entry else "Earlier check · "
            return dict(row,Status=prefix+saved["reason"])
        return dict(row,Status="Missed" if now>=entry else "Awaiting signal")
    call = n.load(path)
    checked, recorded = (n.parse_timestamp(call[k]) for k in ("checked","recorded"))
    if path == alternate:
        from analysis.news_endpoints import signal
        if (n.load(evidence)["pair"] != pair or
                all(len(call["bars"][key]) == 6 for key in (symbol,"SPY"))):
            raise ValueError("Invalid gap study")
        x = signal(call["bars"],symbol,t)
    else:
        x = n.signal(call["bars"],symbol,t)
    if (call["pair"]!=pair or call["symbol"]!=symbol or call["pick"]!=(symbol if x>0 else "SPY")
            or not ready<=checked<entry or not ready<=recorded<entry or recorded>now
            or abs((checked-recorded).total_seconds())>30):
        raise ValueError("Invalid saved call")
    score = n.capture(sources[1] if sources else None,symbol,t,x,root)
    row.update({"Pick":call["pick"],"Recorded UTC":recorded.strftime("%H:%M:%S"),
                "Signal (pp)":round(x,4),"Status":score["status"].capitalize()})
    if score["status"]=="measured":
        row.update({"Correct":score["direction_correct"],"Stock vs SPY (pp)":round(score["price_gap_pp"],4),
                    "After spread vs SPY (pp)":round(score["spread_only_pp"],4),
                    "Stock net vs SPY (pp)":round(score["stock_net_pp"],4),
                    "Pick net vs SPY (pp)":round(score["rule_pp"],4)})
    if path == alternate:
        return {"Ticker":symbol,"Start UTC":row["Start UTC"],"End UTC":row["End UTC"],
                "Status":"Missed" if now>=entry else "Retrying full series",
                "Missing data":n.load(evidence)["reason"],
                **{"Endpoint "+k:v for k,v in row.items() if k not in ("Ticker","Start UTC","End UTC")}}
    return row


def report(root,database,sources=None):
    rows = []
    for symbol,pair in n.selection(root,database).items():
        try:
            row = decide(root,symbol,pair,n.utc_now(),sources)
            if row:
                rows.append(row)
        except (OSError,ValueError,KeyError,TypeError,ArithmeticError) as error:
            rows.append({"Ticker":symbol,"Status":"Unverified "+type(error).__name__})
    return rows


if __name__=="__main__":
    sources = n.clients()
    database = n.Settings.from_env().database_path
    while n.utc_now()<CLOSE+120*n.MIN:
        try:
            print(n.utc_now(),report(Path.cwd(),database,sources),flush=True)
        except Exception as exc:
            print(n.utc_now(),type(exc).__name__,flush=True)
        sleep(60)
