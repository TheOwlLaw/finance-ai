"""Delayed, read-only SIP comparison at paper order completion."""
from math import isfinite
from pathlib import Path
from .afternoon_breadth import load
from .inventory_quotes import boundary, MissingQuote
from .strategy_experiment import digest, NY
from .timeutils import parse_timestamp, utc_now
from .trial_qqq import DELAY, midpoint

ROOT = Path("research_runs/paper-fill-sip-v1")


def compare(root,snapshot,now,market=None,*,include_midpoint=False):
    rows = []
    plan = snapshot["plan"]
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],max_skew_seconds=plan["max_mark_skew_seconds"])
    for order in snapshot["orders"]:
        if order["status"]!="filled":
            continue
        at = parse_timestamp(order["filled_at"])
        symbol,side = order["symbol"],order["side"]
        fill = order["filled_avg_price"]
        if (not at or at.astimezone(NY).date().isoformat()!=order["execution_session"]
                or side not in ("buy","sell") or not isfinite(fill) or fill<=0):
            raise ValueError("Invalid completion")
        row = {"Session":order["execution_session"],"Asset":symbol,"Side":side,
               "Allocation":order["leg"],"Status":"Awaiting delayed data"}
        rows.append(row)
        if now<at+DELAY:
            continue
        key = digest(["sip",limits,order["client_order_id"],symbol,side,at.isoformat(),fill])
        path = root/ROOT/(key+".json")
        if not path.exists() and market is not None:
            from analysis.forecast_watch import publish
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            try:
                quote = boundary(market,at,limits,(symbol,))[symbol]
            except MissingQuote:
                row["Status"] = "No eligible quote"
                continue
            midpoint(quote,at,plan)
            publish(path,dict(key=key,quote=quote,checked=now.isoformat()))
        if not path.exists():
            row["Status"] = "No verified quote yet"
            continue
        saved = load(path)
        if saved["key"]!=key or not at+DELAY<=parse_timestamp(saved["checked"])<=now:
            raise ValueError("Quote evidence mismatch")
        quote = saved["quote"]
        mid = midpoint(quote,at,plan)
        if include_midpoint:
            row["midpoint"] = mid
        sign = 1 if side=="buy" else -1
        touch = quote["ask" if side=="buy" else "bid"]
        row.update({"Status":"Measured","Quote age (s)":round((at-parse_timestamp(quote["time"])).total_seconds(),3),
                    "vs SIP midpoint (bp)":round(sign*10000*(fill/mid-1),2),
                    "vs SIP bid/ask (bp)":round(sign*10000*(fill/touch-1),2)})
    return rows


def refresh(root):
    from .config import Settings
    from .providers.alpaca_data import AlpacaMarketData
    from .storage import Database
    from .trial_ledger import read_trial_snapshot
    cfg = Settings.from_env()
    snapshot = read_trial_snapshot(Database(cfg.database_path),"momentum-forward-paper-v1")
    market = AlpacaMarketData(cfg.alpaca_api_key,cfg.alpaca_secret_key,feed="sip")
    return len(compare(root,snapshot,utc_now(),market))


if __name__=="__main__":
    from time import sleep
    while utc_now()<parse_timestamp("2027-04-02T00:00Z"):
        try:
            print(utc_now(),refresh(Path.cwd()),"completed orders",flush=True)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(300)
